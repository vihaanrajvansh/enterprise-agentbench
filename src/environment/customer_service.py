import logging

from sqlalchemy import or_, select
from sqlalchemy.exc import IntegrityError, SQLAlchemyError
from sqlalchemy.orm import Session, selectinload

from src.environment.business_state import Customer, Order


logger = logging.getLogger(__name__)


class CustomerServiceError(Exception):
    """Base exception for customer service operations."""


class CustomerNotFoundError(CustomerServiceError):
    """Raised when a requested customer does not exist."""


class DuplicateCustomerError(CustomerServiceError):
    """Raised when a customer email or number already exists."""


class InvalidCustomerDataError(CustomerServiceError):
    """Raised when customer information is invalid."""


class CustomerService:
    def __init__(self, db: Session) -> None:
        self.db = db

    @staticmethod
    def _normalize_email(email: str) -> str:
        return email.strip().lower()

    @staticmethod
    def _validate_customer_data(
        full_name: str,
        email: str,
        customer_number: str,
    ) -> None:
        if not full_name.strip():
            raise InvalidCustomerDataError(
                "Customer name cannot be empty."
            )

        if not customer_number.strip():
            raise InvalidCustomerDataError(
                "Customer number cannot be empty."
            )

        normalized_email = email.strip().lower()

        if (
            not normalized_email
            or "@" not in normalized_email
            or "." not in normalized_email.split("@")[-1]
        ):
            raise InvalidCustomerDataError(
                "A valid customer email is required."
            )

    def create_customer(
        self,
        full_name: str | None = None,
        email: str | None = None,
        customer_number: str | None = None,
        phone: str | None = None,
        address: str | None = None,
        name: str | None = None,
    ) -> Customer:
        if name is not None:
            if full_name is not None and full_name != name:
                raise InvalidCustomerDataError(
                    "Name and full_name must match when both are provided."
                )
            full_name = name

        if full_name is None:
            raise InvalidCustomerDataError("Customer name cannot be empty.")

        if email is None:
            raise InvalidCustomerDataError("A valid customer email is required.")

        if customer_number is None:
            customer_number = f"CUST-{email.strip().lower().replace('@', '-').replace('.', '-')}"
        self._validate_customer_data(
            full_name,
            email,
            customer_number,
        )

        customer = Customer(
            full_name=full_name.strip(),
            email=self._normalize_email(email),
            customer_number=customer_number.strip(),
            phone=phone.strip() if phone else None,
            address=address.strip() if address else None,
        )

        try:
            self.db.add(customer)
            self.db.commit()
            self.db.refresh(customer)

            return customer

        except IntegrityError as exc:
            self.db.rollback()
            raise DuplicateCustomerError(
                "A customer with this email or customer number "
                "already exists."
            ) from exc

        except SQLAlchemyError as exc:
            self.db.rollback()
            logger.exception("Failed to create customer.")
            raise CustomerServiceError(
                "Unable to create customer."
            ) from exc

    def get_customer_by_id(self, customer_id: int) -> Customer:
        statement = select(Customer).where(
            Customer.id == customer_id
        )

        customer = self.db.scalar(statement)

        if customer is None:
            raise CustomerNotFoundError(
                f"Customer with ID {customer_id} was not found."
            )

        return customer

    def get_customer_by_email(self, email: str) -> Customer:
        statement = select(Customer).where(
            Customer.email == self._normalize_email(email)
        )

        customer = self.db.scalar(statement)

        if customer is None:
            raise CustomerNotFoundError(
                "Customer with the supplied email was not found."
            )

        return customer

    def get_customer_by_number(
        self,
        customer_number: str,
    ) -> Customer:
        statement = select(Customer).where(
            Customer.customer_number == customer_number.strip()
        )

        customer = self.db.scalar(statement)

        if customer is None:
            raise CustomerNotFoundError(
                f"Customer {customer_number} was not found."
            )

        return customer

    def search_customers(
        self,
        search_term: str,
        limit: int = 20,
    ) -> list[Customer]:
        if limit < 1 or limit > 100:
            raise InvalidCustomerDataError(
                "Search limit must be between 1 and 100."
            )

        term = search_term.strip()

        if not term:
            raise InvalidCustomerDataError(
                "Search term cannot be empty."
            )

        pattern = f"%{term}%"

        statement = (
            select(Customer)
            .where(
                or_(
                    Customer.full_name.ilike(pattern),
                    Customer.email.ilike(pattern),
                    Customer.customer_number.ilike(pattern),
                )
            )
            .order_by(Customer.id)
            .limit(limit)
        )

        return list(self.db.scalars(statement).all())

    def update_customer(
        self,
        customer_id: int,
        full_name: str | None = None,
        email: str | None = None,
        phone: str | None = None,
        address: str | None = None,
        name: str | None = None,
    ) -> Customer:
        if name is not None:
            if full_name is not None and full_name != name:
                raise InvalidCustomerDataError(
                    "Name and full_name must match when both are provided."
                )
            full_name = name

        customer = self.get_customer_by_id(customer_id)

        if full_name is not None:
            if not full_name.strip():
                raise InvalidCustomerDataError(
                    "Customer name cannot be empty."
                )

            customer.full_name = full_name.strip()

        if email is not None:
            if not email.strip():
                raise InvalidCustomerDataError(
                    "Customer email cannot be empty."
                )

            normalized_email = self._normalize_email(email)

            if (
                "@" not in normalized_email
                or "." not in normalized_email.split("@")[-1]
            ):
                raise InvalidCustomerDataError(
                    "A valid customer email is required."
                )

            customer.email = normalized_email

        if phone is not None:
            customer.phone = phone.strip() or None

        if address is not None:
            customer.address = address.strip() or None

        try:
            self.db.commit()
            self.db.refresh(customer)

            return customer

        except IntegrityError as exc:
            self.db.rollback()
            raise DuplicateCustomerError(
                "The supplied email belongs to another customer."
            ) from exc

        except SQLAlchemyError as exc:
            self.db.rollback()
            logger.exception("Failed to update customer.")
            raise CustomerServiceError(
                "Unable to update customer."
            ) from exc

    def deactivate_customer(self, customer_id: int) -> Customer:
        customer = self.get_customer_by_id(customer_id)

        if not customer.is_active:
            return customer

        customer.is_active = False

        try:
            self.db.commit()
            self.db.refresh(customer)

            return customer

        except SQLAlchemyError as exc:
            self.db.rollback()
            logger.exception("Failed to deactivate customer.")
            raise CustomerServiceError(
                "Unable to deactivate customer."
            ) from exc

    def get_customer_order_history(
        self,
        customer_id: int,
        limit: int = 50,
    ) -> list[Order]:
        self.get_customer_by_id(customer_id)

        if limit < 1 or limit > 100:
            raise InvalidCustomerDataError(
                "Order history limit must be between 1 and 100."
            )

        statement = (
            select(Order)
            .where(Order.customer_id == customer_id)
            .options(selectinload(Order.items))
            .order_by(Order.created_at.desc())
            .limit(limit)
        )

        return list(self.db.scalars(statement).all())