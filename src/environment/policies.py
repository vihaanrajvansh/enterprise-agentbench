
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from decimal import Decimal

from sqlalchemy import select
from sqlalchemy.orm import Session

from src.environment.business_state import (
    Delivery,
    DeliveryStatus,
    Invoice,
    InvoiceStatus,
    Order,
    OrderStatus,
    Payment,
    PaymentStatus,
)


@dataclass(frozen=True)
class PolicyDecision:
    allowed: bool
    reason: str
    policy_name: str


class PolicyEngine:
    """Evaluates business rules before sensitive operations."""

    def __init__(
        self,
        db: Session,
        refund_window_days: int = 30,
    ) -> None:
        if refund_window_days < 1:
            raise ValueError(
                "Refund window must be at least one day."
            )

        self.db = db
        self.refund_window_days = refund_window_days

    @staticmethod
    def _deny(reason: str, policy_name: str) -> PolicyDecision:
        return PolicyDecision(
            allowed=False,
            reason=reason,
            policy_name=policy_name,
        )

    @staticmethod
    def _allow(reason: str, policy_name: str) -> PolicyDecision:
        return PolicyDecision(
            allowed=True,
            reason=reason,
            policy_name=policy_name,
        )

    def evaluate_order_cancellation(
        self,
        order_id: int,
    ) -> PolicyDecision:
        policy_name = "order_cancellation"

        order = self.db.get(Order, order_id)

        if order is None:
            return self._deny(
                "Order does not exist.",
                policy_name,
            )

        allowed_statuses = {
            OrderStatus.PENDING,
            OrderStatus.CONFIRMED,
            OrderStatus.PROCESSING,
        }

        if order.status not in allowed_statuses:
            return self._deny(
                "Order status does not permit cancellation.",
                policy_name,
            )

        delivery = self.db.scalar(
            select(Delivery).where(
                Delivery.order_id == order_id
            )
        )

        if delivery is not None and delivery.status in {
            DeliveryStatus.DISPATCHED,
            DeliveryStatus.IN_TRANSIT,
            DeliveryStatus.OUT_FOR_DELIVERY,
            DeliveryStatus.DELIVERED,
        }:
            return self._deny(
                "Order has entered the delivery process and cannot "
                "be cancelled under the current policy.",
                policy_name,
            )

        return self._allow(
            "Order status and delivery state permit cancellation.",
            policy_name,
        )

    def evaluate_refund(
        self,
        order_id: int,
        refund_amount: Decimal,
        as_of: datetime | None = None,
    ) -> PolicyDecision:
        policy_name = "refund_eligibility"

        if (
            not isinstance(refund_amount, Decimal)
            or not refund_amount.is_finite()
            or refund_amount <= Decimal("0.00")
        ):
            return self._deny(
                "Refund amount must be a positive Decimal value.",
                policy_name,
            )

        order = self.db.get(Order, order_id)

        if order is None:
            return self._deny(
                "Order does not exist.",
                policy_name,
            )

        if order.status != OrderStatus.DELIVERED:
            return self._deny(
                "Only delivered orders are eligible for a refund "
                "under the current policy.",
                policy_name,
            )

        delivery = self.db.scalar(
            select(Delivery).where(
                Delivery.order_id == order_id
            )
        )

        if (
            delivery is None
            or delivery.status != DeliveryStatus.DELIVERED
            or delivery.actual_delivery is None
        ):
            return self._deny(
                "Verified delivery information is required "
                "before evaluating a refund.",
                policy_name,
            )

        current_time = as_of or datetime.now(timezone.utc)

        if current_time.tzinfo is None:
            return self._deny(
                "Evaluation time must include a timezone.",
                policy_name,
            )

        delivery_time = delivery.actual_delivery

        if delivery_time.tzinfo is None:
            delivery_time = delivery_time.replace(
                tzinfo=timezone.utc
            )

        if delivery_time > current_time:
            return self._deny(
                "Delivery date cannot be in the future.",
                policy_name,
            )

        deadline = delivery_time + timedelta(
            days=self.refund_window_days
        )

        if current_time > deadline:
            return self._deny(
                "The refund request is outside the permitted "
                f"{self.refund_window_days}-day refund window.",
                policy_name,
            )

        payments = self.db.scalars(
            select(Payment).where(
                Payment.order_id == order_id,
                Payment.status == PaymentStatus.COMPLETED,
            )
        ).all()

        total_paid = sum(
            (payment.amount for payment in payments),
            Decimal("0.00"),
        )

        if total_paid <= Decimal("0.00"):
            return self._deny(
                "No successfully completed payment was found.",
                policy_name,
            )

        existing_refunds = self.db.scalars(
            select(Payment).where(
                Payment.order_id == order_id,
                Payment.status == PaymentStatus.REFUNDED,
            )
        ).all()

        already_refunded = sum(
            (payment.amount for payment in existing_refunds),
            Decimal("0.00"),
        )

        refundable_balance = total_paid - already_refunded

        if refund_amount > refundable_balance:
            return self._deny(
                "Requested refund exceeds the remaining refundable "
                "payment balance.",
                policy_name,
            )

        return self._allow(
            "Order meets the current refund eligibility requirements.",
            policy_name,
        )

    def evaluate_payment(
        self,
        order_id: int,
        payment_amount: Decimal,
    ) -> PolicyDecision:
        policy_name = "payment_recording"

        if (
            not isinstance(payment_amount, Decimal)
            or not payment_amount.is_finite()
            or payment_amount <= Decimal("0.00")
        ):
            return self._deny(
                "Payment amount must be a positive Decimal value.",
                policy_name,
            )

        order = self.db.get(Order, order_id)

        if order is None:
            return self._deny(
                "Order does not exist.",
                policy_name,
            )

        invoice = self.db.scalar(
            select(Invoice).where(
                Invoice.order_id == order_id
            )
        )

        if invoice is None:
            return self._deny(
                "No invoice exists for this order.",
                policy_name,
            )

        if invoice.status == InvoiceStatus.CANCELLED:
            return self._deny(
                "Payments cannot be recorded against cancelled invoices.",
                policy_name,
            )

        outstanding = invoice.total_amount - invoice.amount_paid

        if outstanding <= Decimal("0.00"):
            return self._deny(
                "Invoice has no outstanding balance.",
                policy_name,
            )

        if payment_amount > outstanding:
            return self._deny(
                "Payment exceeds the outstanding invoice balance.",
                policy_name,
            )

        return self._allow(
            "Payment amount is within the outstanding invoice balance.",
            policy_name,
        )