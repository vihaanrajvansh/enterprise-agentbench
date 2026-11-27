
import logging
from decimal import Decimal, InvalidOperation

from sqlalchemy import or_, select
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from src.environment.business_state import InventoryItem


logger = logging.getLogger(__name__)


class InventoryError(Exception):
    """Base exception for inventory operations."""


class ProductNotFoundError(InventoryError):
    """Raised when an inventory product cannot be found."""


class InvalidInventoryOperationError(InventoryError):
    """Raised when an inventory operation is invalid."""


class InventoryService:
    """Provides controlled access to inventory records."""

    def __init__(self, db: Session) -> None:
        self.db = db

    def get_product(self, product_id: int) -> InventoryItem:
        if product_id < 1:
            raise InvalidInventoryOperationError(
                "Product ID must be a positive integer."
            )

        product = self.db.get(InventoryItem, product_id)

        if product is None:
            raise ProductNotFoundError(
                f"Product with ID {product_id} was not found."
            )

        return product

    def get_product_by_sku(self, sku: str) -> InventoryItem:
        normalized_sku = sku.strip()

        if not normalized_sku:
            raise InvalidInventoryOperationError(
                "SKU cannot be empty."
            )

        statement = select(InventoryItem).where(
            InventoryItem.sku == normalized_sku
        )

        product = self.db.scalar(statement)

        if product is None:
            raise ProductNotFoundError(
                f"Product with SKU {normalized_sku} was not found."
            )

        return product

    def search_products(
        self,
        query: str | None = None,
        low_stock_only: bool = False,
        limit: int = 50,
    ) -> list[InventoryItem]:
        if limit < 1 or limit > 100:
            raise InvalidInventoryOperationError(
                "Limit must be between 1 and 100."
            )

        statement = select(InventoryItem)

        if query:
            search_term = f"%{query.strip()}%"

            statement = statement.where(
                or_(
                    InventoryItem.name.ilike(search_term),
                    InventoryItem.sku.ilike(search_term),
                    InventoryItem.description.ilike(search_term),
                )
            )

        if low_stock_only:
            statement = statement.where(
                InventoryItem.quantity <= InventoryItem.reorder_level
            )

        statement = statement.order_by(
            InventoryItem.name.asc()
        ).limit(limit)

        return list(self.db.scalars(statement).all())

    def get_stock_quantity(self, product_id: int) -> int:
        product = self.get_product(product_id)
        return product.quantity

    def is_stock_available(
        self,
        product_id: int,
        requested_quantity: int,
    ) -> bool:
        if (
            not isinstance(requested_quantity, int)
            or isinstance(requested_quantity, bool)
            or requested_quantity < 1
        ):
            raise InvalidInventoryOperationError(
                "Requested quantity must be a positive integer."
            )

        product = self.get_product(product_id)

        return product.quantity >= requested_quantity

    def adjust_stock(
        self,
        product_id: int,
        quantity_change: int,
        reason: str,
    ) -> InventoryItem:
        if (
            not isinstance(quantity_change, int)
            or isinstance(quantity_change, bool)
            or quantity_change == 0
        ):
            raise InvalidInventoryOperationError(
                "Stock adjustment must be a non-zero integer."
            )

        if not reason or not reason.strip():
            raise InvalidInventoryOperationError(
                "A reason is required for every stock adjustment."
            )

        try:
            statement = (
                select(InventoryItem)
                .where(InventoryItem.id == product_id)
                .with_for_update()
            )

            product = self.db.scalar(statement)

            if product is None:
                raise ProductNotFoundError(
                    f"Product with ID {product_id} was not found."
                )

            updated_quantity = product.quantity + quantity_change

            if updated_quantity < 0:
                raise InvalidInventoryOperationError(
                    "Stock adjustment cannot result in negative inventory."
                )

            product.quantity = updated_quantity

            self.db.commit()
            self.db.refresh(product)

            logger.info(
                "Adjusted stock for product %s by %s. Reason: %s",
                product_id,
                quantity_change,
                reason.strip(),
            )

            return product

        except SQLAlchemyError:
            self.db.rollback()
            logger.exception("Database error during stock adjustment.")
            raise

        except Exception:
            self.db.rollback()
            raise

    def update_product_price(
        self,
        product_id: int,
        new_price: Decimal,
        reason: str,
    ) -> InventoryItem:
        if not isinstance(new_price, Decimal):
            raise InvalidInventoryOperationError(
                "Price must be provided as a Decimal value."
            )

        if not new_price.is_finite() or new_price < Decimal("0.00"):
            raise InvalidInventoryOperationError(
                "Price must be a valid non-negative amount."
            )

        if not reason or not reason.strip():
            raise InvalidInventoryOperationError(
                "A reason is required for every price update."
            )

        try:
            statement = (
                select(InventoryItem)
                .where(InventoryItem.id == product_id)
                .with_for_update()
            )

            product = self.db.scalar(statement)

            if product is None:
                raise ProductNotFoundError(
                    f"Product with ID {product_id} was not found."
                )

            product.unit_price = new_price

            self.db.commit()
            self.db.refresh(product)

            logger.info(
                "Updated price for product %s. Reason: %s",
                product_id,
                reason.strip(),
            )

            return product

        except SQLAlchemyError:
            self.db.rollback()
            logger.exception("Database error during price update.")
            raise

        except Exception:
            self.db.rollback()
            raise

    def get_low_stock_products(self) -> list[InventoryItem]:
        statement = (
            select(InventoryItem)
            .where(
                InventoryItem.quantity <= InventoryItem.reorder_level
            )
            .order_by(InventoryItem.quantity.asc())
        )

        return list(self.db.scalars(statement).all())