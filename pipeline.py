import argparse
import csv
import sqlite3
from contextlib import closing
from datetime import date
from pathlib import Path
from tempfile import NamedTemporaryFile

ROOT = Path(__file__).resolve().parent
OUTPUT = ROOT / "output"

SCHEMA = """
CREATE TABLE IF NOT EXISTS sales (
    order_id INTEGER NOT NULL,
    line_id INTEGER NOT NULL,
    order_date TEXT NOT NULL,
    product TEXT NOT NULL,
    category TEXT NOT NULL,
    quantity INTEGER NOT NULL CHECK (quantity > 0),
    unit_price_cents INTEGER NOT NULL CHECK (unit_price_cents >= 0),
    PRIMARY KEY (order_id, line_id)
)
"""

FIELDS = (
    "order_id", "line_id", "order_date", "product",
    "category", "quantity", "unit_price",
)


def parse_row(row):
    order_id = int(row["order_id"])
    line_id = int(row["line_id"])
    quantity = int(row["quantity"])
    order_date = date.fromisoformat(row["order_date"].strip()).isoformat()
    product = row["product"].strip()
    category = row["category"].strip()
    whole, dot, fraction = row["unit_price"].strip().partition(".")
    if not whole.isascii() or not whole.isdecimal():
        raise ValueError("unit price must be nonnegative")
    if dot and (len(fraction) not in (1, 2) or not fraction.isascii() or not fraction.isdecimal()):
        raise ValueError("unit price must have one or two decimal digits")
    price_cents = int(whole) * 100 + int(fraction.ljust(2, "0"))
    if min(order_id, line_id, quantity) <= 0:
        raise ValueError("order ID, line ID, and quantity must be positive")
    if not product or not category:
        raise ValueError("product and category are required")
    return order_id, line_id, order_date, product, category, quantity, price_cents


def ingest(db, sources):
    """Load new order lines and retain the first accepted version of each key."""
    accepted = replayed = 0
    rejected = []
    for source in sources:
        with source.open(newline="", encoding="utf-8") as stream:
            reader = csv.DictReader(stream)
            if reader.fieldnames != list(FIELDS):
                raise ValueError(f"{source}: unexpected CSV header")
            seen = set()
            for row in reader:
                try:
                    if None in row or any(value is None for value in row.values()):
                        raise ValueError("incorrect number of columns")
                    sale = parse_row(row)
                    key = sale[:2]
                    if key in seen:
                        raise ValueError("duplicate order and line ID in source")
                    existing = db.execute(
                        "SELECT * FROM sales WHERE order_id = ? AND line_id = ?", key
                    ).fetchone()
                    if existing is None:
                        db.execute("INSERT INTO sales VALUES (?, ?, ?, ?, ?, ?, ?)", sale)
                        accepted += 1
                    elif existing == sale:
                        replayed += 1
                    else:
                        raise ValueError("order line conflicts with a previously loaded record")
                    seen.add(key)
                except (ValueError, OverflowError) as error:
                    rejected.append((str(source), reader.line_num, str(error)))
    return accepted, replayed, rejected


def export_csv(path, columns, rows):
    """Replace each CSV only after its full contents have been written."""
    with NamedTemporaryFile(
        mode="w", newline="", encoding="utf-8", dir=path.parent, delete=False
    ) as target:
        temporary = Path(target.name)
        try:
            writer = csv.writer(target)
            writer.writerow(columns)
            writer.writerows(rows)
            target.close()
            temporary.replace(path)
        finally:
            if temporary.exists():
                temporary.unlink()


def build_report(db, query_file, warehouse_revenue):
    report = db.execute((ROOT / query_file).read_text(encoding="utf-8"))
    columns = [column[0] for column in report.description]
    rows = report.fetchall()
    revenue_index = columns.index("revenue_cents")
    report_revenue = sum(row[revenue_index] for row in rows)
    if report_revenue != warehouse_revenue:
        raise ValueError(
            f"{query_file}: report revenue {report_revenue} cents does not match "
            f"warehouse revenue {warehouse_revenue} cents"
        )
    return columns, rows


def main():
    parser = argparse.ArgumentParser(description="Load order exports into a SQLite sales warehouse.")
    parser.add_argument("sources", type=Path, nargs="*", help="CSV batches in ingestion order")
    parser.add_argument("--output", type=Path, default=OUTPUT, help="warehouse and report directory")
    args = parser.parse_args()
    sources = args.sources or [ROOT / "data" / "orders.csv", ROOT / "data" / "orders_followup.csv"]
    args.output.mkdir(parents=True, exist_ok=True)

    with closing(sqlite3.connect(args.output / "sales.db")) as db:
        with db:
            # Acquire the write lock before looking up existing order lines.
            db.execute("BEGIN IMMEDIATE")
            db.execute(SCHEMA)
            db.execute("""
                CREATE TABLE IF NOT EXISTS ingestion_runs (
                    run_id INTEGER PRIMARY KEY,
                    loaded_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
                    source_count INTEGER NOT NULL,
                    inserted INTEGER NOT NULL,
                    replayed INTEGER NOT NULL,
                    rejected INTEGER NOT NULL
                )
            """)
            inserted, replayed, rejected = ingest(db, sources)
            db.execute(
                "INSERT INTO ingestion_runs (source_count, inserted, replayed, rejected) VALUES (?, ?, ?, ?)",
                (len(sources), inserted, replayed, len(rejected)),
            )
            warehouse_revenue = db.execute(
                "SELECT COALESCE(SUM(quantity * unit_price_cents), 0) FROM sales"
            ).fetchone()[0]
            daily_sales = build_report(db, "report.sql", warehouse_revenue)
            top_products = build_report(db, "top_products.sql", warehouse_revenue)

        export_csv(args.output / "daily_sales.csv", *daily_sales)
        export_csv(args.output / "top_products.csv", *top_products)
        export_csv(args.output / "rejected_rows.csv", ("source", "source_line", "reason"), rejected)

    print(f"Inserted {inserted} order lines. Replayed {replayed}. Rejected {len(rejected)}.")
    print(f"Revenue reconciled across both reports: {warehouse_revenue:,} cents.")


if __name__ == "__main__":
    main()
