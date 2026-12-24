"""
The source tables: what each one is for, and how its rows are read.

Rows come from two folders. `sap-o2c-data` is the sample and never changes. `imported-data` holds rows added
through the app, so they survive a rebuild of the graph. An imported row updates the sample row with the same key.
"""
import json
import os
from dataclasses import dataclass, field
from functools import lru_cache
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
DATA_DIR = ROOT / "sap-o2c-data"
IMPORT_DIR = Path(os.getenv("IMPORT_DIR") or ROOT / "imported-data")


@dataclass(frozen=True)
class Table:
    title: str
    key: tuple[str, ...]
    required: tuple[str, ...] = ()              # besides the key, for a record that is new
    refs: dict[str, str] = field(default_factory=dict)  # column -> table whose (first) key it points to


# Not loaded on purpose:
# - payments_accounts_receivable: repeats the journal entries (same documents, same amounts) and
#   holds no customer payments; every clearing in it comes from an invoice cancellation.
# - product_plants, product_storage_locations: which product may be kept where, without stock quantities.
TABLES = {
    "sales_order_headers": Table(
        "Sales orders", ("salesOrder",), ("soldToParty", "creationDate", "totalNetAmount"),
        {"soldToParty": "business_partners"}),
    "sales_order_items": Table(
        "Sales order items", ("salesOrder", "salesOrderItem"), ("material",),
        {"salesOrder": "sales_order_headers", "material": "products"}),
    "outbound_delivery_headers": Table("Deliveries", ("deliveryDocument",), ("creationDate",)),
    "outbound_delivery_items": Table(
        "Delivery items", ("deliveryDocument", "deliveryDocumentItem"), ("referenceSdDocument",),
        {"deliveryDocument": "outbound_delivery_headers", "referenceSdDocument": "sales_order_headers",
         "plant": "plants"}),
    "billing_document_headers": Table(
        "Invoices and cancellations", ("billingDocument",), ("billingDocumentType", "creationDate", "totalNetAmount"),
        {"accountingDocument": "journal_entry_items_accounts_receivable",
         "cancelledBillingDocument": "billing_document_headers"}),
    "billing_document_items": Table(
        "Invoice items", ("billingDocument", "billingDocumentItem"), ("material", "referenceSdDocument"),
        {"billingDocument": "billing_document_headers", "referenceSdDocument": "outbound_delivery_headers",
         "material": "products"}),
    "journal_entry_items_accounts_receivable": Table(
        "Accounting entries", ("accountingDocument", "accountingDocumentItem"), ("amountInTransactionCurrency",)),
    "business_partners": Table("Customers", ("businessPartner",), ("businessPartnerFullName",)),
    "business_partner_addresses": Table(
        "Customer addresses", ("businessPartner", "addressId"), (), {"businessPartner": "business_partners"}),
    "products": Table("Products", ("product",)),
    "product_descriptions": Table(
        "Product names", ("product", "language"), ("productDescription",), {"product": "products"}),
    "plants": Table("Plants", ("plant",), ("plantName",)),
}

# Numbers arrive as text. Left that way, sorting is alphabetical and sums fail.
NUMERIC_FIELDS = {
    "totalNetAmount", "netAmount", "amountInTransactionCurrency", "amountInCompanyCodeCurrency",
    "requestedQuantity", "billingQuantity", "grossWeight", "netWeight",
}


def clean(record: dict) -> dict:
    """Make a record storable in Neo4j: numbers as numbers, nested values as JSON text."""
    out = {}
    for key, value in record.items():
        if key in NUMERIC_FIELDS and value not in (None, ""):
            out[key] = float(value)
        elif isinstance(value, (dict, list)):
            out[key] = json.dumps(value)
        else:
            out[key] = value
    return out


def row_key(table: str, row: dict) -> tuple[str, ...]:
    """What identifies a row. Item numbers ignore leading zeros: 000010 and 10 are the same line."""
    return tuple(
        str(row[k]).lstrip("0") if k.endswith("Item") else str(row[k]) for k in TABLES[table].key
    )


def _read(path: Path) -> list[dict]:
    return [clean(json.loads(line)) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]


@lru_cache(maxsize=None)
def sample_rows(table: str) -> tuple[dict, ...]:
    files = sorted((DATA_DIR / table).glob("*.jsonl"))
    if not files:
        raise FileNotFoundError(f"No data files found in {DATA_DIR / table}")
    return tuple(row for f in files for row in _read(f))


def imported_rows(table: str) -> list[dict]:
    path = IMPORT_DIR / f"{table}.jsonl"
    return _read(path) if path.exists() else []


def merge(table: str, *sources) -> dict[tuple, dict]:
    """Rows by key. A later row updates the columns it has and leaves the others as they were."""
    merged: dict[tuple, dict] = {}
    for rows in sources:
        for row in rows:
            key = row_key(table, row)
            merged[key] = {**merged.get(key, {}), **row}
    return merged


def load_all() -> dict[str, list[dict]]:
    return {t: list(merge(t, sample_rows(t), imported_rows(t)).values()) for t in TABLES}


@lru_cache(maxsize=None)
def columns(table: str) -> dict[str, bool]:
    """Every column the table has -> whether it holds true/false."""
    found: dict[str, bool] = {}
    for row in sample_rows(table):
        for name, value in row.items():
            found[name] = found.get(name, False) or isinstance(value, bool)
    return found
