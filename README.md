# X Market Sales Pipeline

A Python and SQLite ETL project that turns fictional X Market order exports into a daily sales report. It processes multiple batches, validates order lines, and keeps an audit trail of what was inserted, replayed, or rejected.

![Bar chart of daily revenue in USD for six days, generated from the sample pipeline output](docs/daily-sales.svg)

The sample totals **$911** across all product categories. November 3 is the highest-revenue day in the sample, at **$198**.

## Run locally

The pipeline uses the Python 3.8+ standard library.

```sh
python3 pipeline.py
```

This loads the two bundled CSV batches into `output/sales.db`. On a fresh warehouse the pipeline inserts **13** order lines, recognizes **1** replay, and rejects **4** records. Running it again inserts **0** order lines and leaves the sales totals unchanged. To watch ingestion batch by batch, or to isolate your own experiment, pass the input files and a separate output directory:

```sh
python3 pipeline.py --output output/demo data/orders.csv
python3 pipeline.py --output output/demo data/orders_followup.csv
```

## What the pipeline produces

| Output | Contents |
| --- | --- |
| `sales.db` | The Sales table contains one row per accepted order line. The `ingestion_runs` table records the timestamp and row counts for each run. |
| `daily_sales.csv` | Daily order counts, units, and revenue in cents by category. Orders spanning two categories count once in each category. |
| `rejected_rows.csv` | The source file, line number, and reason for each rejection in the latest run. |

### How the load handles replays

An order can contain several products, so the pipeline uses **order ID + line ID** as the unique key. Within a batch it rejects repeated accepted keys. Across batches it skips exact replays and rejects different values for an existing key. This makes retries safe for immutable order exports. The database updates and run audit commit together, so a malformed file header aborts the entire load. Prices are stored as integer cents.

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
