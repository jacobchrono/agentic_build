"""Reconcile the synthetic Q1 v1 model independently against local silver data."""

import json
import sys
from pathlib import Path

import pandas as pd
import xlsxwriter
from openpyxl import load_workbook


def audit(run: Path, destination: Path):
    meta = json.loads((run / "manifest.json").read_text())
    if meta["source"] != "SYNTHETIC" or meta["risk"] != "BLOCKED":
        raise ValueError("Only synthetic blocked drafts supported")
    silver = Path("data/silver") / meta["snapshot"]
    statements = pd.read_parquet(silver / "fact_financial_normalized.parquet")
    prices = pd.read_parquet(silver / "fact_price_daily.parquet")
    book = load_workbook(next(run.glob("ACI_Market*.xlsx")), data_only=True)
    screen = book["Universe_Screener"]
    quarter = load_workbook(
        next(run.glob("ACI_Quarterly*.xlsx")), data_only=True
    ).active
    data = pd.DataFrame(list(screen.values)[4:], columns=list(screen.values)[3])
    if len(data) != 5 or data.security.nunique() != 5:
        raise ValueError("Coverage")
    review = []
    checks = []
    for i, row in enumerate(data.itertuples(), 7):
        history = statements[statements.issuer == row.issuer].sort_values("period")
        recent = history.tail(4)
        last = recent.iloc[-1]
        fcf = sum(recent.ocf - recent.capex)
        series = prices[prices.security == row.security].sort_values("session")
        close = series.adjusted.iloc[-1]
        prior = series.loc[
            series.session == pd.Timestamp("2024-12-31", tz="UTC"), "adjusted"
        ].item()

        def compare(metric, actual, expected, row=row):
            if not abs(actual - expected) < 1e-8:
                raise ValueError((row.security, metric))
            checks.append(
                [row.evidence, metric, actual, expected, actual - expected, "PASS"]
            )

        compare("Q1 return", quarter.cell(i, 5).value, close / prior - 1)
        compare("Price", row.price, close)
        compare("FCF", row.fcf, fcf)
        for scenario, growth in meta["settings"]["scenarios"].items():
            # Backward recursion discounts both interim flows and the terminal value.
            cash = fcf * (1 + growth) ** 5
            terminal = cash * 1.02 / 0.08
            ev = terminal
            for year in range(5, 0, -1):
                ev = (ev + fcf * (1 + growth) ** year) / 1.10
            compare(
                scenario,
                getattr(row, scenario),
                (ev + last.cash - last.debt) / last.shares,
            )
            if scenario == "Base":
                share = terminal / (1.1**5) / ev
        review.append(
            [
                row.evidence,
                close,
                row.Bear / close - 1,
                row.Base / close - 1,
                share,
                last.ocf / last.revenue,
                "Watch",
                "Next quarterly filing",
                "Review if OCF / sales falls below prior quarter",
            ]
        )
    with xlsxwriter.Workbook(
        destination, {"strings_to_formulas": False, "strings_to_urls": False}
    ) as out:
        title = out.add_format(
            {
                "bg_color": "#10243A",
                "font_color": "white",
                "bold": True,
                "valign": "vcenter",
            }
        )
        pct = out.add_format({"num_format": "0.00%;(0.00%)"})
        num = out.add_format({"num_format": "0.000000"})
        for name, rows, headers in [
            (
                "Thesis review",
                review,
                [
                    "ID",
                    "Price USD",
                    "Bear gap",
                    "Base gap",
                    "Terminal / EV",
                    "OCF / sales",
                    "Stance",
                    "Review event",
                    "Challenge trigger",
                ],
            ),
            (
                "Model checks",
                checks,
                ["ID", "Metric", "Workbook", "Recomputed", "Difference", "Status"],
            ),
        ]:
            sheet = out.add_worksheet(name)
            sheet.hide_gridlines(2)
            sheet.freeze_panes(5, 1)
            sheet.set_column("A:G", 18)
            sheet.set_column("H:H", 26)
            sheet.set_column("I:I", 54)
            sheet.set_row(0, 30)
            sheet.merge_range(
                "A1:F1", "AEGIS   /   SYNTHETIC   /   31 MAR 2025   /   " + name, title
            )
            sheet.merge_range(
                "A2:F2",
                "Internal draft only. Portfolio blocked. Scenario gaps are model differences, not forecasts of returns.",
            )
            sheet.merge_range("A3:F3", "Source   " + meta["snapshot"])
            for j, h in enumerate(headers):
                sheet.write(4, j, h, title)
            for k, values in enumerate(rows, 5):
                for j, v in enumerate(values):
                    fmt = (
                        pct
                        if name == "Thesis review" and 2 <= j <= 5
                        else num
                        if isinstance(v, float)
                        else None
                    )
                    sheet.write(k, j, v, fmt)
            sheet.autofilter(4, 0, len(rows) + 4, len(headers) - 1)
    print(len(checks), "checks passed")


if __name__ == "__main__":
    audit(Path(sys.argv[1]), Path(sys.argv[2]))
