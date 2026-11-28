"""Render a README preview from the pipeline's daily sales CSV using ReportLab."""
import csv
from collections import defaultdict
from pathlib import Path

from reportlab.graphics import renderSVG
from reportlab.graphics.charts.barcharts import VerticalBarChart
from reportlab.graphics.shapes import Drawing, Rect, String
from reportlab.lib.colors import HexColor

ROOT = Path(__file__).resolve().parents[1]


def main():
    totals = defaultdict(int)
    with (ROOT / "output" / "daily_sales.csv").open(newline="", encoding="utf-8") as report:
        for row in csv.DictReader(report):
            totals[row["order_date"]] += int(row["revenue_cents"])

    drawing = Drawing(720, 315)
    navy = HexColor("#172B43")
    drawing.add(Rect(0, 0, 720, 315, fillColor=HexColor("#F2F7FB"), strokeColor=None))
    drawing.add(String(42, 276, "X Market daily sales", fontName="Helvetica-Bold",
                       fontSize=25, fillColor=navy))
    drawing.add(String(42, 249, "Revenue in USD across all categories · Fictional orders",
                       fontSize=12, fillColor=navy))
    chart = VerticalBarChart()
    chart.x, chart.y = 75, 55
    chart.width, chart.height = 600, 155
    days = sorted(totals)
    chart.data = [[totals[day] / 100 for day in days]]
    chart.categoryAxis.categoryNames = [f"{day[5:7]}/{day[8:]}" for day in days]
    chart.categoryAxis.labels.fontSize = 11
    chart.valueAxis.valueMin = 0
    chart.valueAxis.labelTextFormat = "$%g"
    chart.bars[0].fillColor = HexColor("#157A83")
    chart.bars[0].strokeColor = None
    drawing.add(chart)
    renderSVG.drawToFile(drawing, str(ROOT / "docs" / "daily-sales.svg"))


if __name__ == "__main__":
    main()
