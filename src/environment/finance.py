
import logging
from datetime import datetime, timezone
from decimal import Decimal, InvalidOperation, ROUND_HALF_UP

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError, SQLAlchemyError
from sqlalchemy.orm import Session, selectinload

from src.environment.business_state import (
    Invoice,
    InvoiceStatus,
    Order,
    Payment,
    PaymentStatus,
)


logger = logging.getLogger(__name__)

CENT = Decimal("0.01")


class FinanceError(Exception):
    """Base exception for financial operations."""


class InvoiceNotFoundError(FinanceError):
    """Raised when an invoice cannot be found."""


class PaymentNotFoundError(FinanceError):
    """Raised when a payment cannot be found."""


class InvalidFinancialOperationError(FinanceError):
    """Raised when a financial operation is invalid."""


class FinanceService:
    """Manages invoices, payments, and outstanding balances."""

    def __init__(self, db: Session) -> None:
        self.db = db

    @staticmethod
    def _validate_amount(amount: Decimal) -> Decimal:
        if not isinstance(amount, Decimal):
            raise InvalidFinancialOperationError(
                "Financial amounts must use Decimal."
            )

        if not amount.is_finite() or amount <= Decimal("0"):
            raise InvalidFinancialOperationError(
                "Amount must be a positive finite value."
            )

        normalized = amount.quantize(
            CENT,
            rounding=ROUND_HALF_UP,
        )

        if normalized != amount:
            raise InvalidFinancialOperationError(
                "Amount cannot contain more than two decimal places."
            )

        return normalized

    def get_invoice_by_id(self, invoice_id: int) -> Invoice:
        statement = (
            select(Invoice)
            .options(selectinload(Invoice.order))
            .where(Invoice.id == invoice_id)
        )

        invoice = self.db.scalar(statement)

        if invoice is None:
            raise InvoiceNotFoundError(
                f"Invoice with ID {invoice_id} was not found."
            )

        return invoice

    def get_invoice_by_number(
        self,
        invoice_number: str,
    ) -> Invoice:
        normalized_number = invoice_number.strip()

        if not normalized_number:
            raise InvalidFinancialOperationError(
                "Invoice number cannot be empty."
            )

        statement = (
            select(Invoice)
            .options(selectinload(Invoice.order))
            .where(Invoice.invoice_number == normalized_number)
        )

        invoice = self.db.scalar(statement)

        if invoice is None:
            raise InvoiceNotFoundError(
                f"Invoice {normalized_number} was not found."
            )

        return invoice

    def get_invoice_by_order_id(self, order_id: int) -> Invoice:
        statement = (
            select(Invoice)
            .options(selectinload(Invoice.order))
            .where(Invoice.order_id == order_id)
        )

        invoice = self.db.scalar(statement)

        if invoice is None:
            raise InvoiceNotFoundError(
                f"No invoice exists for order {order_id}."
            )

        return invoice

    def create_invoice(
        self,
        order_id: int,
        invoice_number: str,
        due_date: datetime | None = None,
    ) -> Invoice:
        normalized_number = invoice_number.strip()

        if not normalized_number:
            raise InvalidFinancialOperationError(
                "Invoice number cannot be empty."
            )

        try:
            order_statement = (
                select(Order)
                .where(Order.id == order_id)
                .with_for_update()
            )

            order = self.db.scalar(order_statement)

            if order is None:
                raise InvalidFinancialOperationError(
                    f"Order {order_id} does not exist."
                )

            existing_invoice = self.db.scalar(
                select(Invoice).where(
                    Invoice.order_id == order_id
                )
            )

            if existing_invoice is not None:
                raise InvalidFinancialOperationError(
                    "This order already has an invoice."
                )

            if due_date is not None and not isinstance(
                due_date,
                datetime,
            ):
                raise InvalidFinancialOperationError(
                    "Due date must be a datetime value."
                )

            invoice = Invoice(
                invoice_number=normalized_number,
                order_id=order_id,
                total_amount=order.total_amount,
                amount_paid=Decimal("0.00"),
                status=InvoiceStatus.UNPAID,
                due_date=due_date,
            )

            self.db.add(invoice)
            self.db.commit()
            self.db.refresh(invoice)

            logger.info(
                "Created invoice %s for order %s",
                invoice.invoice_number,
                order_id,
            )

            return self.get_invoice_by_id(invoice.id)

        except IntegrityError as exc:
            self.db.rollback()
            raise InvalidFinancialOperationError(
                "Invoice creation failed because of a database "
                "constraint violation."
            ) from exc

        except SQLAlchemyError:
            self.db.rollback()
            logger.exception("Database error during invoice creation.")
            raise

        except Exception:
            self.db.rollback()
            raise

    def get_order_payments(self, order_id: int) -> list[Payment]:
        statement = (
            select(Payment)
            .where(Payment.order_id == order_id)
            .order_by(Payment.created_at.desc())
        )

        return list(self.db.scalars(statement).all())

    def get_payment_by_transaction_id(
        self,
        transaction_id: str,
    ) -> Payment:
        normalized_id = transaction_id.strip()

        if not normalized_id:
            raise InvalidFinancialOperationError(
                "Transaction ID cannot be empty."
            )

        statement = select(Payment).where(
            Payment.transaction_id == normalized_id
        )

        payment = self.db.scalar(statement)

        if payment is None:
            raise PaymentNotFoundError(
                f"Payment {normalized_id} was not found."
            )

        return payment

    def get_outstanding_balance(self, invoice_id: int) -> Decimal:
        invoice = self.get_invoice_by_id(invoice_id)

        return (
            invoice.total_amount - invoice.amount_paid
        ).quantize(CENT)

    def record_payment(
        self,
        order_id: int,
        transaction_id: str,
        amount: Decimal,
        payment_method: str,
        status: PaymentStatus = PaymentStatus.COMPLETED,
    ) -> Payment:
        normalized_id = transaction_id.strip()
        normalized_method = payment_method.strip()

        if not normalized_id:
            raise InvalidFinancialOperationError(
                "Transaction ID cannot be empty."
            )

        if not normalized_method:
            raise InvalidFinancialOperationError(
                "Payment method cannot be empty."
            )

        if not isinstance(status, PaymentStatus):
            raise InvalidFinancialOperationError(
                "Invalid payment status."
            )

        if status == PaymentStatus.REFUNDED:
            raise InvalidFinancialOperationError(
                "Refunded payments must be handled through "
                "the dedicated refund workflow."
            )

        normalized_amount = self._validate_amount(amount)

        try:
            order_statement = (
                select(Order)
                .where(Order.id == order_id)
                .with_for_update()
            )

            order = self.db.scalar(order_statement)

            if order is None:
                raise InvalidFinancialOperationError(
                    f"Order {order_id} does not exist."
                )

            invoice_statement = (
                select(Invoice)
                .where(Invoice.order_id == order_id)
                .with_for_update()
            )

            invoice = self.db.scalar(invoice_statement)

            if invoice is None:
                raise InvoiceNotFoundError(
                    f"No invoice exists for order {order_id}."
                )

            existing_payment = self.db.scalar(
                select(Payment).where(
                    Payment.transaction_id == normalized_id
                )
            )

            if existing_payment is not None:
                raise InvalidFinancialOperationError(
                    "This transaction ID has already been recorded."
                )

            if invoice.status == InvoiceStatus.CANCELLED:
                raise InvalidFinancialOperationError(
                    "Payments cannot be recorded against a cancelled invoice."
                )

            if status == PaymentStatus.COMPLETED:
                outstanding = (
                    invoice.total_amount - invoice.amount_paid
                )

                if normalized_amount > outstanding:
                    raise InvalidFinancialOperationError(
                        "Payment exceeds the outstanding invoice balance."
                    )

            payment = Payment(
                transaction_id=normalized_id,
                order_id=order_id,
                amount=normalized_amount,
                status=status,
                payment_method=normalized_method,
            )

            self.db.add(payment)

            if status == PaymentStatus.COMPLETED:
                invoice.amount_paid += normalized_amount

                if invoice.amount_paid == invoice.total_amount:
                    invoice.status = InvoiceStatus.PAID
                else:
                    invoice.status = InvoiceStatus.PARTIALLY_PAID

            self.db.commit()
            self.db.refresh(payment)

            logger.info(
                "Recorded payment %s for order %s with status %s",
                normalized_id,
                order_id,
                status.value,
            )

            return payment

        except IntegrityError as exc:
            self.db.rollback()
            raise InvalidFinancialOperationError(
                "Payment could not be recorded because of a database "
                "constraint violation."
            ) from exc

        except SQLAlchemyError:
            self.db.rollback()
            logger.exception("Database error while recording payment.")
            raise

        except Exception:
            self.db.rollback()
            raise

    def get_overdue_invoices(
        self,
        as_of: datetime | None = None,
    ) -> list[Invoice]:
        reference_time = as_of or datetime.now(timezone.utc)

        if reference_time.tzinfo is None:
            raise InvalidFinancialOperationError(
                "The overdue reference time must include a timezone."
            )

        statement = (
            select(Invoice)
            .options(selectinload(Invoice.order))
            .where(
                Invoice.due_date < reference_time,
                Invoice.amount_paid < Invoice.total_amount,
                Invoice.status.in_(
                    [
                        InvoiceStatus.UNPAID,
                        InvoiceStatus.PARTIALLY_PAID,
                        InvoiceStatus.OVERDUE,
                    ]
                ),
            )
            .order_by(Invoice.due_date.asc())
        )

        return list(self.db.scalars(statement).all())

    def mark_invoice_overdue(self, invoice_id: int) -> Invoice:
        try:
            statement = (
                select(Invoice)
                .where(Invoice.id == invoice_id)
                .with_for_update()
            )

            invoice = self.db.scalar(statement)

            if invoice is None:
                raise InvoiceNotFoundError(
                    f"Invoice with ID {invoice_id} was not found."
                )

            if invoice.due_date is None:
                raise InvalidFinancialOperationError(
                    "An invoice without a due date cannot be overdue."
                )

            if invoice.status in {
                InvoiceStatus.PAID,
                InvoiceStatus.CANCELLED,
            }:
                raise InvalidFinancialOperationError(
                    "Paid or cancelled invoices cannot be marked overdue."
                )

            now = datetime.now(timezone.utc)

            due_date = invoice.due_date

            if due_date.tzinfo is None:
                due_date = due_date.replace(tzinfo=timezone.utc)

            if due_date >= now:
                raise InvalidFinancialOperationError(
                    "Invoice due date has not passed."
                )

            if invoice.amount_paid >= invoice.total_amount:
                raise InvalidFinancialOperationError(
                    "Fully paid invoices cannot be marked overdue."
                )

            invoice.status = InvoiceStatus.OVERDUE

            self.db.commit()
            self.db.refresh(invoice)

            logger.info(
                "Marked invoice %s as overdue",
                invoice.invoice_number,
            )

            return self.get_invoice_by_id(invoice.id)

        except SQLAlchemyError:
            self.db.rollback()
            logger.exception("Database error while updating invoice status.")
            raise

        except Exception:
            self.db.rollback()
            raise