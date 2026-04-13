"""Column mapping system: canonical field definitions and auto-detection."""

import logging
from difflib import SequenceMatcher

logger = logging.getLogger(__name__)

# Canonical fields organized by analysis module.
# Each field has: name, description, expected data type, common aliases for auto-detection.
CANONICAL_FIELDS: dict[str, list[dict]] = {
    "sales": [
        {
            "field": "date",
            "description": "Sale/transaction date",
            "data_type": "date",
            "required": True,
            "aliases": [
                "date", "sale_date", "transaction_date", "order_date", "invoice_date",
                "bill_date", "sold_on", "created_at", "txn_date",
            ],
        },
        {
            "field": "product_name",
            "description": "Product or service name",
            "data_type": "string",
            "required": True,
            "aliases": [
                "product", "product_name", "item", "item_name", "service",
                "description", "sku_name", "goods", "particular", "particulars",
            ],
        },
        {
            "field": "quantity",
            "description": "Quantity sold",
            "data_type": "number",
            "required": False,
            "aliases": [
                "qty", "quantity", "units", "units_sold", "count", "nos", "pcs",
            ],
        },
        {
            "field": "unit_price",
            "description": "Price per unit",
            "data_type": "currency",
            "required": False,
            "aliases": [
                "price", "unit_price", "rate", "mrp", "selling_price", "unit_rate",
            ],
        },
        {
            "field": "total_amount",
            "description": "Total sale amount",
            "data_type": "currency",
            "required": True,
            "aliases": [
                "amount", "total", "total_amount", "sale_amount", "net_amount",
                "revenue", "value", "gross_amount", "invoice_amount", "bill_amount",
            ],
        },
        {
            "field": "customer_name",
            "description": "Customer name",
            "data_type": "string",
            "required": False,
            "aliases": [
                "customer", "customer_name", "buyer", "client", "party_name",
                "sold_to", "bill_to",
            ],
        },
        {
            "field": "category",
            "description": "Product category or type",
            "data_type": "string",
            "required": False,
            "aliases": [
                "category", "product_category", "type", "product_type", "group",
                "product_group", "department",
            ],
        },
        {
            "field": "channel",
            "description": "Sales channel (online, store, etc.)",
            "data_type": "string",
            "required": False,
            "aliases": [
                "channel", "sales_channel", "source", "platform", "medium",
            ],
        },
        {
            "field": "region",
            "description": "Geographic region",
            "data_type": "string",
            "required": False,
            "aliases": [
                "region", "location", "city", "state", "area", "zone", "territory",
            ],
        },
        {
            "field": "discount",
            "description": "Discount amount",
            "data_type": "currency",
            "required": False,
            "aliases": ["discount", "discount_amount", "disc", "rebate"],
        },
        {
            "field": "tax_amount",
            "description": "Tax amount (GST/sales tax)",
            "data_type": "currency",
            "required": False,
            "aliases": [
                "tax", "tax_amount", "gst", "gst_amount", "sales_tax", "vat",
                "cgst", "sgst", "igst",
            ],
        },
    ],
    "orders": [
        {
            "field": "order_id",
            "description": "Order ID or number",
            "data_type": "string",
            "required": True,
            "aliases": [
                "order_id", "order_no", "order_number", "invoice_no", "invoice_number",
                "bill_no", "reference", "ref_no",
            ],
        },
        {
            "field": "order_date",
            "description": "Date order was placed",
            "data_type": "date",
            "required": True,
            "aliases": [
                "order_date", "date", "placed_on", "created_at", "booking_date",
            ],
        },
        {
            "field": "status",
            "description": "Order status (pending, shipped, delivered, cancelled)",
            "data_type": "string",
            "required": True,
            "aliases": [
                "status", "order_status", "fulfillment_status", "delivery_status", "state",
            ],
        },
        {
            "field": "total_amount",
            "description": "Order total amount",
            "data_type": "currency",
            "required": True,
            "aliases": [
                "amount", "total", "total_amount", "order_amount", "order_value",
            ],
        },
        {
            "field": "shipped_date",
            "description": "Date order was shipped",
            "data_type": "date",
            "required": False,
            "aliases": ["shipped_date", "ship_date", "dispatch_date", "dispatched_on"],
        },
        {
            "field": "delivered_date",
            "description": "Date order was delivered",
            "data_type": "date",
            "required": False,
            "aliases": ["delivered_date", "delivery_date", "received_date"],
        },
        {
            "field": "customer_name",
            "description": "Customer name",
            "data_type": "string",
            "required": False,
            "aliases": ["customer", "customer_name", "buyer", "party_name"],
        },
    ],
    "inventory": [
        {
            "field": "product_name",
            "description": "Product name",
            "data_type": "string",
            "required": True,
            "aliases": [
                "product", "product_name", "item", "item_name", "sku", "sku_name",
                "goods", "material",
            ],
        },
        {
            "field": "sku_code",
            "description": "SKU or product code",
            "data_type": "string",
            "required": False,
            "aliases": ["sku", "sku_code", "product_code", "item_code", "barcode"],
        },
        {
            "field": "current_stock",
            "description": "Current stock quantity",
            "data_type": "number",
            "required": True,
            "aliases": [
                "stock", "current_stock", "qty", "quantity", "on_hand",
                "stock_qty", "available", "balance", "closing_stock",
            ],
        },
        {
            "field": "min_stock_level",
            "description": "Minimum stock threshold",
            "data_type": "number",
            "required": False,
            "aliases": [
                "min_stock", "min_level", "reorder_level", "safety_stock",
                "minimum", "threshold",
            ],
        },
        {
            "field": "unit_cost",
            "description": "Cost per unit",
            "data_type": "currency",
            "required": False,
            "aliases": [
                "cost", "unit_cost", "cost_price", "purchase_price", "buying_price",
            ],
        },
        {
            "field": "category",
            "description": "Product category",
            "data_type": "string",
            "required": False,
            "aliases": ["category", "product_category", "group", "type"],
        },
    ],
    "payments": [
        {
            "field": "date",
            "description": "Payment/invoice date",
            "data_type": "date",
            "required": True,
            "aliases": [
                "date", "payment_date", "invoice_date", "due_date", "txn_date",
            ],
        },
        {
            "field": "customer_name",
            "description": "Customer or party name",
            "data_type": "string",
            "required": True,
            "aliases": [
                "customer", "customer_name", "party", "party_name", "debtor", "client",
            ],
        },
        {
            "field": "invoice_amount",
            "description": "Invoice total amount",
            "data_type": "currency",
            "required": True,
            "aliases": [
                "amount", "invoice_amount", "total", "bill_amount", "receivable",
            ],
        },
        {
            "field": "amount_paid",
            "description": "Amount already paid",
            "data_type": "currency",
            "required": False,
            "aliases": [
                "paid", "amount_paid", "received", "collected", "payment_amount",
            ],
        },
        {
            "field": "balance_due",
            "description": "Outstanding balance",
            "data_type": "currency",
            "required": False,
            "aliases": [
                "balance", "balance_due", "outstanding", "due", "pending",
            ],
        },
        {
            "field": "due_date",
            "description": "Payment due date",
            "data_type": "date",
            "required": False,
            "aliases": ["due_date", "payment_due", "due_on", "expected_date"],
        },
        {
            "field": "payment_status",
            "description": "Payment status (paid, partial, overdue)",
            "data_type": "string",
            "required": False,
            "aliases": ["status", "payment_status", "paid_status"],
        },
    ],
    "expenses": [
        {
            "field": "date",
            "description": "Expense date",
            "data_type": "date",
            "required": True,
            "aliases": [
                "date", "expense_date", "payment_date", "bill_date", "txn_date",
            ],
        },
        {
            "field": "category",
            "description": "Expense category (rent, salary, utilities, etc.)",
            "data_type": "string",
            "required": True,
            "aliases": [
                "category", "expense_category", "type", "expense_type", "head",
                "account_head", "ledger",
            ],
        },
        {
            "field": "amount",
            "description": "Expense amount",
            "data_type": "currency",
            "required": True,
            "aliases": [
                "amount", "expense_amount", "total", "value", "debit",
            ],
        },
        {
            "field": "vendor",
            "description": "Vendor or payee name",
            "data_type": "string",
            "required": False,
            "aliases": [
                "vendor", "payee", "supplier", "party", "paid_to", "creditor",
            ],
        },
        {
            "field": "description",
            "description": "Expense description or note",
            "data_type": "string",
            "required": False,
            "aliases": [
                "description", "narration", "note", "remarks", "particular",
            ],
        },
        {
            "field": "payment_method",
            "description": "Payment method (cash, bank, UPI, card)",
            "data_type": "string",
            "required": False,
            "aliases": [
                "payment_method", "mode", "payment_mode", "method", "paid_via",
            ],
        },
    ],
}


def get_canonical_fields() -> dict[str, list[dict]]:
    """Return all canonical fields grouped by module."""
    result = {}
    for module, fields in CANONICAL_FIELDS.items():
        result[module] = [
            {
                "field": f["field"],
                "description": f["description"],
                "data_type": f["data_type"],
                "required": f["required"],
            }
            for f in fields
        ]
    return result


def auto_detect_mappings(
    columns: list[dict], module: str
) -> list[dict]:
    """Auto-detect column mappings based on column names and types.

    Args:
        columns: List of column metadata dicts with 'name' and 'detected_type'.
        module: The analysis module to map for (e.g., 'sales', 'inventory').

    Returns:
        List of suggested mappings with confidence scores.
    """
    if module not in CANONICAL_FIELDS:
        return []

    canonical = CANONICAL_FIELDS[module]
    suggestions = []
    used_columns = set()

    # First pass: exact and alias matches
    for field_def in canonical:
        best_match = None
        best_score = 0.0

        for col in columns:
            if col["name"] in used_columns:
                continue

            col_name_lower = col["name"].lower().strip().replace(" ", "_")
            score = 0.0

            # Check exact alias match
            if col_name_lower in field_def["aliases"]:
                score = 1.0
            else:
                # Fuzzy match against aliases
                for alias in field_def["aliases"]:
                    ratio = SequenceMatcher(None, col_name_lower, alias).ratio()
                    if ratio > score:
                        score = ratio

            # Boost score if data type matches
            if col.get("detected_type") == field_def["data_type"]:
                score = min(score + 0.1, 1.0)

            if score > best_score and score >= 0.5:
                best_score = score
                best_match = col["name"]

        if best_match:
            used_columns.add(best_match)
            suggestions.append({
                "source_column": best_match,
                "mapped_field": field_def["field"],
                "data_type": field_def["data_type"],
                "module": module,
                "confidence": round(best_score, 2),
                "is_required": field_def["required"],
            })

    return suggestions
