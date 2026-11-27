from collections import defaultdict
from collections.abc import Mapping, Sequence
from decimal import Decimal, InvalidOperation

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError, SQLAlchemyError
from sqlalchemy.orm import Session, selectinload

from src.environment.business_state import (
    Customer,
    InventoryItem,
    Order,
    OrderItem,
    OrderStatus,
)


class OrderManagementError(Exception):
    """Base exception for order management operations."""


class OrderNotFoundError(OrderManagementError):
    """Raised when an order cannot be found."""


class CustomerNotFoundError(OrderManagementError):
    """Raised when the customer does not exist."""


class InvalidOrderOperationError(OrderManagementError):
    """Raised when an order operation violates a business invariant."""


class InsufficientInventoryError(OrderManagementError):
    """Raised when there is not enough inventory for an order."""


class OrderManagementService:
    def __init__(self, db: Session) -> None:
        self.db = db

    def get_order_by_id(self, order_id: int) -> Order:
        statement = (
            select(Order)
            .options(
                selectinload(Order.items),
                selectinload(Order.customer),
            )
            .where(Order.id == order_id)
        )

        order = self.db.scalar(statement)

        if order is None:
            raise OrderNotFoundError(
                f"Order with ID {order_id} was not found."
            )

        return order

    def get_order_by_number(self, order_number: str) -> Order:
        normalized_number = order_number.strip()

        if not normalized_number:
            raise InvalidOrderOperationError(
                "Order number cannot be empty."
            )

        statement = (
            select(Order)
            .options(
                selectinload(Order.items),
                selectinload(Order.customer),
            )
            .where(Order.order_number == normalized_number)
        )

        order = self.db.scalar(statement)

        if order is None:
            raise OrderNotFoundError(
                f"Order {normalized_number} was not found."
            )

        return order

    def get_customer_orders(
        self,
        customer_id: int,
        limit: int = 50,
    ) -> list[Order]:
        if type(customer_id) is not int or customer_id <= 0:
            raise InvalidOrderOperationError(
                "Customer ID must be a positive integer."
            )

        if type(limit) is not int or not 1 <= limit <= 200:
            raise InvalidOrderOperationError(
                "Limit must be between 1 and 200."
            )

        customer = self.db.get(Customer, customer_id)

        if customer is None:
            raise CustomerNotFoundError(
                f"Customer with ID {customer_id} was not found."
            )

        statement = (
            select(Order)
            .options(selectinload(Order.items))
            .where(Order.customer_id == customer_id)
            .order_by(Order.created_at.desc())
            .limit(limit)
        )

        return list(self.db.scalars(statement).all())

    def create_order(
        self,
        customer_id: int,
        order_number: str,
        items: Sequence[Mapping[str, int]],
    ) -> Order:
        if type(customer_id) is not int or customer_id <= 0:
            raise InvalidOrderOperationError(
                "Customer ID must be a positive integer."
            )

        normalized_number = order_number.strip()

        if not normalized_number:
            raise InvalidOrderOperationError(
                "Order number cannot be empty."
            )

        if not items:
            raise InvalidOrderOperationError(
                "An order must contain at least one item."
            )

        quantities: dict[int, int] = defaultdict(int)

        for item in items:
            if not isinstance(item, Mapping):
                raise InvalidOrderOperationError(
                    "Each order item must be an object."
                )

            product_id = item.get("product_id")
            quantity = item.get("quantity")

            if type(product_id) is not int or product_id <= 0:
                raise InvalidOrderOperationError(
                    "Every product ID must be a positive integer."
                )

            if type(quantity) is not int or quantity <= 0:
                raise InvalidOrderOperationError(
                    "Every item quantity must be a positive integer."
                )

            quantities[product_id] += quantity

        try:
            customer = self.db.get(Customer, customer_id)

            if customer is None:
                raise CustomerNotFoundError(
                    f"Customer with ID {customer_id} was not found."
                )

            if not customer.is_active:
                raise InvalidOrderOperationError(
                    "Orders cannot be created for inactive customers."
                )

            existing_order = self.db.scalar(
                select(Order.id).where(
                    Order.order_number == normalized_number
                )
            )

            if existing_order is not None:
                raise InvalidOrderOperationError(
                    f"Order number {normalized_number} already exists."
                )

            product_ids = sorted(quantities)

            inventory_statement = (
                select(InventoryItem)
                .where(InventoryItem.id.in_(product_ids))
                .order_by(InventoryItem.id)
                .with_for_update()
            )

            inventory_items = list(
                self.db.scalars(inventory_statement).all()
            )

            inventory_by_id = {
                inventory_item.id: inventory_item
                for inventory_item in inventory_items
            }

            if len(inventory_by_id) != len(product_ids):
                missing_ids = sorted(
                    set(product_ids) - set(inventory_by_id)
                )
                raise InvalidOrderOperationError(
                    f"Inventory items not found: {missing_ids}."
                )

            order_total = Decimal("0.00")
            order_lines: list[OrderItem] = []

            for product_id, requested_quantity in quantities.items():
                inventory_item = inventory_by_id[product_id]

                if inventory_item.quantity < requested_quantity:
                    raise InsufficientInventoryError(
                        f"Insufficient stock for inventory item "
                        f"{product_id}."
                    )

                unit_price = Decimal(str(inventory_item.unit_price))

                if not unit_price.is_finite() or unit_price < 0:
                    raise InvalidOrderOperationError(
                        f"Invalid price for inventory item {product_id}."
                    )

                line_total = unit_price * requested_quantity
                order_total += line_total

                order_lines.append(
                    OrderItem(
                        product_id=product_id,
                        quantity=requested_quantity,
                        unit_price=unit_price,
                    )
                )

            order = Order(
                customer_id=customer_id,
                order_number=normalized_number,
                status=OrderStatus.PENDING,
                total_amount=order_total,
            )

            order.items.extend(order_lines)

            for product_id, requested_quantity in quantities.items():
                inventory_by_id[product_id].quantity -= requested_quantity

            self.db.add(order)
            self.db.commit()

            return self.get_order_by_id(order.id)

        except (OrderManagementError, InvalidOrderOperationError):
            self.db.rollback()
            raise

        except IntegrityError as exc:
            self.db.rollback()
            raise InvalidOrderOperationError(
                "The order could not be created because it conflicts "
                "with an existing record."
            ) from exc

        except SQLAlchemyError as exc:
            self.db.rollback()
            raise OrderManagementError(
                "A database error occurred while creating the order."
            ) from exc

    def update_order_status(
        self,
        order_id: int,
        new_status: OrderStatus,
    ) -> Order:
        allowed_transitions = {
            OrderStatus.PENDING: {
                OrderStatus.CONFIRMED,
            },
            OrderStatus.CONFIRMED: {
                OrderStatus.PROCESSING,
            },
            OrderStatus.PROCESSING: {
                OrderStatus.SHIPPED,
            },
            OrderStatus.SHIPPED: {
                OrderStatus.DELIVERED,
            },
        }

        if not isinstance(new_status, OrderStatus):
            raise InvalidOrderOperationError(
                "The supplied order status is invalid."
            )

        try:
            statement = (
                select(Order)
                .where(Order.id == order_id)
                .with_for_update()
            )

            order = self.db.scalar(statement)

            if order is None:
                raise OrderNotFoundError(
                    f"Order with ID {order_id} was not found."
                )

            permitted_statuses = allowed_transitions.get(
                order.status,
                set(),
            )

            if new_status not in permitted_statuses:
                raise InvalidOrderOperationError(
                    f"Order cannot move from {order.status.value} "
                    f"to {new_status.value}."
                )

            order.status = new_status
            self.db.commit()

            return self.get_order_by_id(order_id)

        except OrderManagementError:
            self.db.rollback()
            raise

        except SQLAlchemyError as exc:
            self.db.rollback()
            raise OrderManagementError(
                "A database error occurred while updating the order."
            ) from exc

    def cancel_order(self, order_id: int) -> Order:
        try:
            statement = (
                select(Order)
                .options(selectinload(Order.items))
                .where(Order.id == order_id)
                .with_for_update()
            )

            order = self.db.scalar(statement)

            if order is None:
                raise OrderNotFoundError(
                    f"Order with ID {order_id} was not found."
                )

            cancellable_statuses = {
                OrderStatus.PENDING,
                OrderStatus.CONFIRMED,
                OrderStatus.PROCESSING,
            }

            if order.status not in cancellable_statuses:
                raise InvalidOrderOperationError(
                    f"An order with status {order.status.value} "
                    "cannot be cancelled."
                )

            product_ids = sorted(
                {item.product_id for item in order.items}
            )

            inventory_statement = (
                select(InventoryItem)
                .where(InventoryItem.id.in_(product_ids))
                .order_by(InventoryItem.id)
                .with_for_update()
            )

            inventory_items = list(
                self.db.scalars(inventory_statement).all()
            )

            inventory_by_id = {
                item.id: item for item in inventory_items
            }

            for order_item in order.items:
                inventory_item = inventory_by_id.get(
                    order_item.product_id
                )

                if inventory_item is None:
                    raise InvalidOrderOperationError(
                        "Cannot cancel the order because an inventory "
                        f"record is missing for product "
                        f"{order_item.product_id}."
                    )

                inventory_item.quantity += order_item.quantity

            order.status = OrderStatus.CANCELLED

            self.db.commit()

            return self.get_order_by_id(order_id)

        except OrderManagementError:
            self.db.rollback()
            raise

        except SQLAlchemyError as exc:
            self.db.rollback()
            raise OrderManagementError(
                "A database error occurred while cancelling the order."
            ) from exc