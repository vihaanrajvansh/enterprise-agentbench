
from typing import Any


def build_tool_schema(
    name: str,
    description: str,
    properties: dict[str, Any],
    required: list[str] | None = None,
) -> dict[str, Any]:
    if not name.strip():
        raise ValueError("Tool name cannot be empty.")

    if not description.strip():
        raise ValueError("Tool description cannot be empty.")

    if not isinstance(properties, dict):
        raise ValueError("Properties must be a dictionary.")

    required = required or []

    unknown_fields = set(required) - set(properties)

    if unknown_fields:
        raise ValueError(
            f"Required fields are missing from properties: "
            f"{sorted(unknown_fields)}"
        )

    return {
        "type": "function",
        "function": {
            "name": name,
            "description": description,
            "parameters": {
                "type": "object",
                "properties": properties,
                "required": required,
                "additionalProperties": False,
            },
        },
    }


GET_ORDER_SCHEMA = build_tool_schema(
    name="get_order",
    description="Retrieve an order using its order ID.",
    properties={
        "order_id": {
            "type": "integer",
            "description": "The unique ID of the order.",
        }
    },
    required=["order_id"],
)


GET_CUSTOMER_SCHEMA = build_tool_schema(
    name="get_customer",
    description="Retrieve a customer using their customer ID.",
    properties={
        "customer_id": {
            "type": "integer",
            "description": "The unique ID of the customer.",
        }
    },
    required=["customer_id"],
)


GET_INVENTORY_ITEM_SCHEMA = build_tool_schema(
    name="get_inventory_item",
    description="Retrieve an inventory item using its SKU.",
    properties={
        "sku": {
            "type": "string",
            "description": "The stock keeping unit of the product.",
        }
    },
    required=["sku"],
)


GET_DELIVERY_SCHEMA = build_tool_schema(
    name="get_delivery",
    description="Retrieve delivery information using a tracking number.",
    properties={
        "tracking_number": {
            "type": "string",
            "description": "The delivery tracking number.",
        }
    },
    required=["tracking_number"],
)


GET_INVOICE_SCHEMA = build_tool_schema(
    name="get_invoice",
    description="Retrieve an invoice using its invoice number.",
    properties={
        "invoice_number": {
            "type": "string",
            "description": "The unique invoice number.",
        }
    },
    required=["invoice_number"],
)


GET_OUTSTANDING_BALANCE_SCHEMA = build_tool_schema(
    name="get_outstanding_balance",
    description="Check the outstanding balance for an order.",
    properties={
        "order_id": {
            "type": "integer",
            "description": "The unique ID of the order.",
        }
    },
    required=["order_id"],
)


CANCEL_ORDER_SCHEMA = build_tool_schema(
    name="cancel_order",
    description="Request cancellation of an eligible order.",
    properties={
        "order_id": {
            "type": "integer",
            "description": "The unique ID of the order.",
        }
    },
    required=["order_id"],
)


SEARCH_CUSTOMERS_SCHEMA = build_tool_schema(
    name="search_customers",
    description="Search customers by name or email.",
    properties={
        "query": {
            "type": "string",
            "description": "The customer name or email to search for.",
        }
    },
    required=["query"],
)


ALL_TOOL_SCHEMAS = [
    GET_ORDER_SCHEMA,
    GET_CUSTOMER_SCHEMA,
    GET_INVENTORY_ITEM_SCHEMA,
    GET_DELIVERY_SCHEMA,
    GET_INVOICE_SCHEMA,
    GET_OUTSTANDING_BALANCE_SCHEMA,
    CANCEL_ORDER_SCHEMA,
    SEARCH_CUSTOMERS_SCHEMA,
]


def get_all_tool_schemas() -> list[dict[str, Any]]:
    return ALL_TOOL_SCHEMAS.copy()