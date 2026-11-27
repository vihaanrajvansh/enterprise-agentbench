
import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from src.environment.business_state import Base, Customer
from src.environment.customer_service import (
    CustomerNotFoundError,
    CustomerService,
    DuplicateCustomerError,
)


@pytest.fixture
def db_session():
    engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )

    Base.metadata.create_all(bind=engine)

    TestingSessionLocal = sessionmaker(
        bind=engine,
        expire_on_commit=False,
    )

    session = TestingSessionLocal()

    try:
        yield session
    finally:
        session.close()
        Base.metadata.drop_all(bind=engine)
        engine.dispose()


@pytest.fixture
def customer_service(db_session):
    return CustomerService(db_session)


def test_create_customer(customer_service):
    customer = customer_service.create_customer(
        name="Test Customer",
        email="customer@example.com",
        phone="08012345678",
    )

    assert customer.id is not None
    assert customer.name == "Test Customer"
    assert customer.email == "customer@example.com"


def test_get_customer_by_email(customer_service):
    customer_service.create_customer(
        name="Test Customer",
        email="customer@example.com",
        phone="08012345678",
    )

    customer = customer_service.get_customer_by_email(
        "customer@example.com"
    )

    assert customer is not None
    assert customer.name == "Test Customer"


def test_duplicate_customer_email(customer_service):
    customer_service.create_customer(
        name="Test Customer",
        email="customer@example.com",
        phone="08012345678",
    )

    with pytest.raises(DuplicateCustomerError):
        customer_service.create_customer(
            name="Another Customer",
            email="customer@example.com",
            phone="08087654321",
        )


def test_update_customer(customer_service):
    customer = customer_service.create_customer(
        name="Test Customer",
        email="customer@example.com",
        phone="08012345678",
    )

    updated = customer_service.update_customer(
        customer.id,
        name="Updated Customer",
    )

    assert updated.name == "Updated Customer"


def test_deactivate_customer(customer_service):
    customer = customer_service.create_customer(
        name="Test Customer",
        email="customer@example.com",
        phone="08012345678",
    )

    deactivated = customer_service.deactivate_customer(
        customer.id
    )

    assert deactivated.is_active is False


def test_get_missing_customer(customer_service):
    with pytest.raises(CustomerNotFoundError):
        customer_service.get_customer_by_id(999999)