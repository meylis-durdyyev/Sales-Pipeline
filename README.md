# X Market Sales Pipeline

A beginner data engineering portfolio project inspired by the X Market shopping app. It processes a fictional order export and produces a daily sales report by product category.

```text
orders.csv -> Python validation -> SQLite sales table -> SQL daily sales report
                         |
                         +-> rejected_rows.csv
```

## Run locally

Use Python 3.8 or later. The project uses the Python standard library.

```sh
python3 pipeline.py
```

The script reads `data/orders.csv` and writes these files under `output/`:

- `sales.db` holds one record per valid order line.
- `daily_sales.csv` shows daily order counts, units and revenue by category.
- `rejected_rows.csv` lists the source line and reason for each rejected record.

The sample loads **5 order lines** and rejects **3**. On November 1, Electronics shows 2 orders, 3 units and 12,500 cents in revenue. The full sales table contains 9 units and 21,000 cents in revenue.

## How it works

Python reads the CSV and checks dates, required fields, positive quantities and valid prices. An order can contain multiple lines, so the order ID and line ID together identify one record. The first valid copy of each record is loaded. Money is stored in integer cents so arithmetic stays exact for the sample.

Each run replaces the sales table contents inside a SQLite transaction. Running the same input twice produces the same report. In `report.sql`, `GROUP BY` creates one row per day and category, `COUNT(DISTINCT order_id)` counts orders within that group, and `SUM(quantity * unit_price_cents)` calculates revenue. An order with products across two categories counts once in each category.

## Practice the pipeline

1. Add a valid order line and predict which report row changes before rerunning.
2. Add a duplicate and inspect the rejection log.
3. Write a SQL query to rank products by total revenue.
4. Explain why an order ID alone would discard valid rows from an order with multiple products.
