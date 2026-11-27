
from datetime import datetime, timezone
from decimal import Decimal

from sqlalchemy import select
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session, selectinload

from src.environment.business_state import (
    Delivery,
    DeliveryStatus,
    Order,
    OrderStatus,
)


class DeliveryError(Exception):
    pass


class DeliveryNotFoundError(DeliveryError):
    pass


class InvalidDeliveryOperationError(DeliveryError):
    pass


class DeliveryService:
    ALLOWED_TRANSITIONS = {
        DeliveryStatus.PENDING: {
            DeliveryStatus.DISPATCHED,
            DeliveryStatus.FAILED,
        },
        DeliveryStatus.DISPATCHED: {
            DeliveryStatus.IN_TRANSIT,
            DeliveryStatus.FAILED,
        },
        DeliveryStatus.IN_TRANSIT: {
            DeliveryStatus.OUT_FOR_DELIVERY,
            DeliveryStatus.FAILED,
            DeliveryStatus.RETURNED,
        },
        DeliveryStatus.OUT_FOR_DELIVERY: {
            DeliveryStatus.DELIVERED,
            DeliveryStatus.FAILED,
            DeliveryStatus.RETURNED,
        },
        DeliveryStatus.FAILED: set(),
        DeliveryStatus.DELIVERED: set(),
        DeliveryStatus.RETURNED: set(),
    }

    def __init__(self, db: Session):
        self.db = db

    def get_delivery_by_id(self, delivery_id: int) -> Delivery:
        statement = (
            select(Delivery)
            .options(selectinload(Delivery.order))
            .where(Delivery.id == delivery_id)
        )

        delivery = self.db.scalar(statement)

        if delivery is None:
            raise DeliveryNotFoundError(
                f"Delivery with ID {delivery_id} was not found."
            )

        return delivery

    def get_delivery_by_tracking_number(
        self,
        tracking_number: str,
    ) -> Delivery:
        tracking_number = tracking_number.strip()

        if not tracking_number:
            raise InvalidDeliveryOperationError(
                "Tracking number cannot be empty."
            )

        statement = (
            select(Delivery)
            .options(selectinload(Delivery.order))
            .where(Delivery.tracking_number == tracking_number)
        )

        delivery = self.db.scalar(statement)

        if delivery is None:
            raise DeliveryNotFoundError(
                f"Delivery {tracking_number} was not found."
            )

        return delivery

    def get_delivery_by_order_id(self, order_id: int) -> Delivery:
        statement = (
            select(Delivery)
            .options(selectinload(Delivery.order))
            .where(Delivery.order_id == order_id)
        )

        delivery = self.db.scalar(statement)

        if delivery is None:
            raise DeliveryNotFoundError(
                f"No delivery record exists for order {order_id}."
            )

        return delivery

    def get_deliveries_by_status(
        self,
        status: DeliveryStatus,
    ) -> list[Delivery]:
        if not isinstance(status, DeliveryStatus):
            raise InvalidDeliveryOperationError(
                "A valid delivery status is required."
            )

        statement = (
            select(Delivery)
            .options(selectinload(Delivery.order))
            .where(Delivery.status == status)
            .order_by(Delivery.created_at.desc())
        )

        return list(self.db.scalars(statement).all())

    def update_delivery_status(
        self,
        tracking_number: str,
        new_status: DeliveryStatus,
        actual_delivery: datetime | None = None,
    ) -> Delivery:
        if not isinstance(new_status, DeliveryStatus):
            raise InvalidDeliveryOperationError(
                "A valid delivery status is required."
            )

        delivery = self.get_delivery_by_tracking_number(
            tracking_number
        )

        if new_status == delivery.status:
            if actual_delivery is not None:
                raise InvalidDeliveryOperationError(
                    "The delivery already has this status."
                )
            return delivery

        allowed_statuses = self.ALLOWED_TRANSITIONS[
            delivery.status
        ]

        if new_status not in allowed_statuses:
            raise InvalidDeliveryOperationError(
                f"Transition from {delivery.status.value} "
                f"to {new_status.value} is not permitted."
            )

        if new_status == DeliveryStatus.DELIVERED:
            if actual_delivery is None:
                actual_delivery = datetime.now(timezone.utc)

            self._validate_datetime(actual_delivery)

        elif actual_delivery is not None:
            raise InvalidDeliveryOperationError(
                "Actual delivery time can only be recorded "
                "when the delivery is marked as delivered."
            )

        try:
            delivery.status = new_status

            if new_status == DeliveryStatus.DELIVERED:
                delivery.actual_delivery = actual_delivery

                order = self.db.get(Order, delivery.order_id)

                if order is None:
                    raise DeliveryError(
                        "The associated order could not be found."
                    )

                order.status = OrderStatus.DELIVERED

            self.db.commit()
            self.db.refresh(delivery)

            return self.get_delivery_by_id(delivery.id)

        except Exception:
            self.db.rollback()
            raise

    def update_estimated_delivery(
        self,
        tracking_number: str,
        estimated_delivery: datetime,
    ) -> Delivery:
        self._validate_datetime(estimated_delivery)

        delivery = self.get_delivery_by_tracking_number(
            tracking_number
        )

        if delivery.status in {
            DeliveryStatus.DELIVERED,
            DeliveryStatus.RETURNED,
        }:
            raise InvalidDeliveryOperationError(
                "Estimated delivery cannot be changed "
                "for a completed or returned delivery."
            )

        try:
            delivery.estimated_delivery = estimated_delivery

            self.db.commit()
            self.db.refresh(delivery)

            return delivery

        except SQLAlchemyError as exc:
            self.db.rollback()
            raise DeliveryError(
                "Failed to update estimated delivery."
            ) from exc

    def find_delayed_deliveries(
        self,
        as_of: datetime | None = None,
    ) -> list[Delivery]:
        if as_of is None:
            as_of = datetime.now(timezone.utc)

        self._validate_datetime(as_of)

        active_statuses = {
            DeliveryStatus.PENDING,
            DeliveryStatus.DISPATCHED,
            DeliveryStatus.IN_TRANSIT,
            DeliveryStatus.OUT_FOR_DELIVERY,
        }

        statement = (
            select(Delivery)
            .options(selectinload(Delivery.order))
            .where(
                Delivery.status.in_(active_statuses),
                Delivery.estimated_delivery.is_not(None),
            )
        )

        deliveries = self.db.scalars(statement).all()

        delayed = []

        for delivery in deliveries:
            estimated = delivery.estimated_delivery

            if estimated is None:
                continue

            if estimated.tzinfo is None:
                estimated = estimated.replace(tzinfo=timezone.utc)

            if estimated < as_of:
                delayed.append(delivery)

        return delayed

    @staticmethod
    def _validate_datetime(value: datetime) -> None:
        if not isinstance(value, datetime):
            raise InvalidDeliveryOperationError(
                "A valid datetime value is required."
            )

        if value.tzinfo is None or value.utcoffset() is None:
            raise InvalidDeliveryOperationError(
                "Datetime values must include timezone information."
            )