"""Build the static demo from two actual runs of the sample pipeline."""
import csv
import json
import shutil
import sqlite3
import subprocess
import sys
from contextlib import closing
from pathlib import Path
from tempfile import TemporaryDirectory

ROOT = Path(__file__).resolve().parents[1]


def read_report(directory, name):
    with (directory / name).open(newline="", encoding="utf-8") as stream:
        return list(csv.DictReader(stream))


def main(destination):
    destination.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory() as directory:
        output = Path(directory)
        command = [
            sys.executable, "pipeline.py", "--output", directory,
            "data/orders.csv", "data/orders_followup.csv",
        ]
        subprocess.run(command, cwd=ROOT, check=True)
        first = read_report(output, "daily_sales.csv")
        subprocess.run(command, cwd=ROOT, check=True)
        daily = read_report(output, "daily_sales.csv")
        if first != daily:
            raise ValueError("Sales report changed after replay")

        with closing(sqlite3.connect(output / "sales.db")) as db:
            db.row_factory = sqlite3.Row
            runs = [dict(row) for row in db.execute(
                "SELECT inserted, replayed, rejected FROM ingestion_runs ORDER BY run_id"
            )]
        payload = {
            "daily": daily,
            "products": read_report(output, "top_products.csv"),
            "rejections": read_report(output, "rejected_rows.csv"),
            "runs": runs,
        }
        for name in ("daily_sales.csv", "top_products.csv", "rejected_rows.csv"):
            shutil.copyfile(output / name, destination / name)
    for name in ("orders.csv", "orders_followup.csv"):
        shutil.copyfile(ROOT / "data" / name, destination / name)
    for name in ("index.html", "style.css", "demo.js"):
        shutil.copyfile(ROOT / "demo" / name, destination / name)
    (destination / "reports.json").write_text(json.dumps(payload), encoding="utf-8")


if __name__ == "__main__":
    main(Path(sys.argv[1]))
