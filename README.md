# X Market Sales Pipeline

[![Verify sales pipeline](https://github.com/meylis-durdyyev/Sales-Pipeline/actions/workflows/verify.yml/badge.svg?branch=main)](https://github.com/meylis-durdyyev/Sales-Pipeline/actions/workflows/verify.yml)

A Python and SQLite ETL project that turns fictional X Market order exports into a daily sales report. It processes multiple batches, validates order lines, and keeps an audit trail of what was inserted, replayed, or rejected.

**[Open the live demo](https://meylis-durdyyev.github.io/Sales-Pipeline/)** to filter daily revenue, check product rankings, compare pipeline runs, and investigate rejected records. GitHub Actions generates the demo data by running the pipeline twice on the bundled batches.

![Bar chart of daily revenue in USD for six days, generated from the sample pipeline output](docs/daily-sales.svg)

The sample totals **$911** across all product categories. November 3 is the highest-revenue day in the sample, at **$198**.

## 60-second demo

From the repository root, run these commands in a macOS or Linux shell with Python 3.8+. The temporary directory gives each demo a fresh warehouse.

```sh
demo_dir=$(mktemp -d)
python3 pipeline.py --output "$demo_dir" data/orders.csv data/orders_followup.csv
python3 pipeline.py --output "$demo_dir" data/orders.csv data/orders_followup.csv
cat "$demo_dir/top_products.csv"
```

Expected pipeline output:

```text
Inserted 13 order lines. Replayed 1. Rejected 4.
Revenue reconciled across both reports: 91,100 cents.
Inserted 0 order lines. Replayed 14. Rejected 4.
Revenue reconciled across both reports: 91,100 cents.
```

Revenue stays at **$911** when both batches are replayed. To run the bundled inputs with the default output directory, use `python3 pipeline.py`.

## What the pipeline produces

| Output | Contents |
| --- | --- |
| `sales.db` | The Sales table contains one row per accepted order line. The `ingestion_runs` table records the timestamp and row counts for each run. |
| `daily_sales.csv` | Daily order counts, units, and revenue in cents by category. Orders spanning two categories count once in each category. |
| `top_products.csv` | Products ranked by revenue, with units sold and revenue in cents. |
| `rejected_rows.csv` | The source file, line number, and reason for each rejection in the latest run. |

### Top products in the sample

| Product | Units sold | Revenue |
| --- | ---: | ---: |
| Notebook | 28 | $336 |
| Wireless Mouse | 4 | $300 |
| USB Cable | 11 | $275 |

The [ranking query](top_products.sql) groups by product and category. Before committing the load or exporting reports, the pipeline sums each report's revenue and compares it with a direct total from the sales table. A mismatch aborts the run.

### How the load handles replays

An order can contain several products, so the pipeline uses **order ID + line ID** as the unique key. Within a batch it rejects repeated accepted keys. Across batches it skips exact replays and rejects different values for an existing key. This makes retries safe for immutable order exports. The database updates and run audit commit together, so a malformed file header aborts the entire load. Prices are stored as integer cents.

**Example rejection.** Line 2 of `data/orders_followup.csv` changes order **101**, line **1**, from **2** USB cables to **9**. The rejection log points to that source line and records `order line conflicts with a previously loaded record`. The warehouse keeps the original quantity of 2, so the changed line adds no revenue.

The CSV reports reflect the most recent completed export. Run the pipeline again to regenerate them if an export is interrupted. Use separate output directories for independent runs.

### Regenerate the chart

With ReportLab installed in your Python environment, run `python3 docs/render_chart.py` after loading the sample data into a fresh `output/` directory.

## Verify the pipeline

```sh
python3 -m unittest discover -s tests -v
```

The integration test checks revenue totals, replay behavior, rejection reasons, and rollback when a later input file has an invalid header. GitHub Actions runs it on pushes and pull requests.

## Where to take it next

- **Dimensional warehouse model.** Add date and product dimensions plus a sales fact table once the input has stable product IDs. This gives you a concrete star schema to explain in an interview.
- **PySpark and Delta Lake.** Port the same transformations after you can explain and reproduce the local pipeline. Compare both outputs using the same input.
- **Azure Data Factory and Power BI.** Orchestrate the Spark job and build a report from the cleaned data once the transformations are stable.
