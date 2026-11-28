import csv
import sqlite3
from datetime import date
from pathlib import Path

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


def main():
    sales = []
    rejected = []
    seen = set()
    with (ROOT / "data" / "orders.csv").open(newline="", encoding="utf-8") as source:
        reader = csv.DictReader(source)
        if reader.fieldnames != list(FIELDS):
            raise ValueError("orders.csv has an unexpected header")
        for row in reader:
            try:
                if None in row or any(value is None for value in row.values()):
                    raise ValueError("incorrect number of columns")
                sale = parse_row(row)
                key = sale[:2]
                if key in seen:
                    raise ValueError("duplicate order and line ID")
            except ValueError as error:
                rejected.append((reader.line_num, str(error)))
                continue
            seen.add(key)
            sales.append(sale)

    OUTPUT.mkdir(exist_ok=True)
    with sqlite3.connect(OUTPUT / "sales.db") as db:
        db.execute(SCHEMA)
        db.execute("DELETE FROM sales")
        db.executemany("INSERT INTO sales VALUES (?, ?, ?, ?, ?, ?, ?)", sales)
        report = db.execute((ROOT / "report.sql").read_text(encoding="utf-8"))
        with (OUTPUT / "daily_sales.csv").open("w", newline="", encoding="utf-8") as target:
            writer = csv.writer(target)
            writer.writerow([column[0] for column in report.description])
            writer.writerows(report)

    with (OUTPUT / "rejected_rows.csv").open("w", newline="", encoding="utf-8") as target:
        writer = csv.writer(target)
        writer.writerow(("source_line", "reason"))
        writer.writerows(rejected)

    print(f"Loaded {len(sales)} order lines. Rejected {len(rejected)}. See output/.")


if __name__ == "__main__":
    main()
