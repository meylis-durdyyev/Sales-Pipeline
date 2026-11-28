import csv
import sqlite3
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


class PipelineTest(unittest.TestCase):
    def test_incremental_load_replay_and_failed_batch(self):
        with tempfile.TemporaryDirectory() as directory:
            output = Path(directory)
            command = [sys.executable, str(ROOT / "pipeline.py"), "--output", directory]
            subprocess.run(command, check=True)
            report = output / "daily_sales.csv"
            first_report = report.read_bytes()
            products = output / "top_products.csv"
            first_products = products.read_bytes()
            with products.open(newline="") as stream:
                rankings = [(row["product"], int(row["revenue_cents"])) for row in csv.DictReader(stream)]
            self.assertEqual(rankings, [
                ("Notebook", 33600), ("Wireless Mouse", 30000), ("USB Cable", 27500),
            ])
            with report.open(newline="") as stream:
                self.assertEqual(sum(int(row["revenue_cents"]) for row in csv.DictReader(stream)), 91100)
            with (output / "rejected_rows.csv").open(newline="") as rejected:
                reasons = [row["reason"] for row in csv.DictReader(rejected)]
            self.assertEqual(len(reasons), 4)
            self.assertIn("order line conflicts with a previously loaded record", reasons)

            subprocess.run(command, check=True)
            self.assertEqual(first_report, report.read_bytes())
            self.assertEqual(first_products, products.read_bytes())

            # The insert from the first file must roll back if the next file is malformed.
            new_batch = output / "new.csv"
            header = (ROOT / "data" / "orders.csv").read_text().splitlines()[0]
            new_batch.write_text(header + "\n999,1,2026-11-07,Notebook,Stationery,1,12.00\n")
            broken_batch = output / "broken.csv"
            broken_batch.write_text("unexpected_header\n")
            result = subprocess.run(command + [str(new_batch), str(broken_batch)],
                                    capture_output=True, text=True)
            self.assertNotEqual(result.returncode, 0)
            self.assertIn("unexpected CSV header", result.stderr)
            self.assertEqual(first_report, report.read_bytes())
            self.assertEqual(first_products, products.read_bytes())

            with sqlite3.connect(output / "sales.db") as db:
                totals = db.execute("SELECT COUNT(*), SUM(quantity * unit_price_cents) FROM sales")
                self.assertEqual(totals.fetchone(), (13, 91100))
                runs = db.execute("SELECT inserted, replayed, rejected FROM ingestion_runs ORDER BY run_id")
                self.assertEqual(runs.fetchall(), [(13, 1, 4), (0, 14, 4)])


if __name__ == "__main__":
    unittest.main()
