"""
Loads the sample data into Neo4j from scratch, then runs the graph analytics.

Not loaded on purpose:
- payments_accounts_receivable: repeats the journal entries (same documents, same amounts) and
  holds no customer payments; every clearing in it comes from an invoice cancellation.
- product_plants, product_storage_locations: which product may be kept where, without stock quantities.
"""
from dotenv import load_dotenv

load_dotenv()

import json  # noqa: E402
import sys  # noqa: E402
from pathlib import Path  # noqa: E402

from app.services.gds_analytics import GraphAnalyticsEngine  # noqa: E402
from app.services.graph_builder import GraphBuilder  # noqa: E402

DATA_DIR = Path(__file__).resolve().parents[2] / "sap-o2c-data"

NODES = [
    ("business_partners", "Customer", "businessPartner"),
    ("products", "Product", "product"),
    ("sales_order_headers", "SalesOrder", "salesOrder"),
    ("outbound_delivery_headers", "Delivery", "deliveryDocument"),
    ("billing_document_headers", "BillingDocument", "billingDocument"),
    ("journal_entry_items_accounts_receivable", "JournalEntry", "accountingDocument"),
]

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


def load(table: str) -> list[dict]:
    files = sorted((DATA_DIR / table).glob("*.jsonl"))
    if not files:
        sys.exit(f"No data files found in {DATA_DIR / table}")
    return [clean(json.loads(line)) for f in files for line in f.read_text().splitlines() if line.strip()]


def main():
    builder = GraphBuilder()
    tables = {name: load(name) for name, _, _ in NODES}  # read everything first, so bad data cannot leave us empty
    names = ["business_partner_addresses", "product_descriptions", "sales_order_items",
             "outbound_delivery_items", "billing_document_items", "plants"]
    tables.update({name: load(name) for name in names})

    print("1/4 Loading records")
    builder.clear()
    builder.setup_constraints()
    for table, label, id_field in NODES:
        builder.insert_nodes(label, id_field, tables[table])
        print(f"    {label}: {len(tables[table])}")
    builder.set_customer_details(tables["business_partner_addresses"])
    builder.set_product_names(tables["product_descriptions"])

    print("2/4 Linking records")
    builder.link_customer_to_order(tables["sales_order_headers"])
    builder.link_order_to_product(tables["sales_order_items"])
    builder.link_delivery_to_order(tables["outbound_delivery_items"])
    builder.link_delivery_to_plant(tables["outbound_delivery_items"], tables["plants"])
    builder.link_billing_items(tables["billing_document_items"])
    builder.link_billing_to_accounting(tables["billing_document_headers"])

    print("3/4 Working out invoice and order status")
    builder.classify_billing()
    builder.set_flow_status()

    print("4/4 Graph analytics")
    GraphAnalyticsEngine().run_all_analytics()
    builder.stamp_version()
    print("Done.")


if __name__ == "__main__":
    main()
