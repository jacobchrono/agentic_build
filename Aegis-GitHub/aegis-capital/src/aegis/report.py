"""Render internal drafts exclusively from the frozen demo snapshot."""

import pandas as pd
import xlsxwriter
from docx import Document
from docx.shared import Pt, RGBColor

from .agents import LIMITS
from .providers import REGISTRY

LABEL = "DEMO / SYNTHETIC    •    INTERNAL DRAFT    /    2025 Q1"
BASIS = "USD millions except prices. FCF equals operating cash flow less capital spending. The model assumes no cash interest and treats FCF as unlevered."
BLOCK = "BLOCKED • Five names cannot meet the minimum breadth. No simulated orders or positions."


def workbook(path, frame, prices, facts, macro, tasks, sid, settings):
    sectors = frame.groupby("sector", as_index=False)[
        ["momentum", "margin", "growth"]
    ].mean()
    history = prices.pivot(
        index="session", columns="security", values="adjusted"
    ).reset_index()
    history.session = history.session.dt.strftime("%Y-%m-%d")
    facts = facts.copy()
    for k in ["period", "available_at"]:
        facts[k] = facts[k].astype(str)
    macro = macro.astype(str)
    tables = {
        "Universe_Screener": frame,
        "Sector_Analysis": sectors,
        "Company_Explorer": facts,
        "Earnings_Tracker": facts.groupby("issuer").tail(1)[
            ["issuer", "period", "available_at", "profit"]
        ],
        "Valuation": frame[["security", "price", "Bear", "Base", "Bull", "bear_gap"]],
        "Macro_Dashboard": macro,
        **{
            name: pd.DataFrame(
                {"Minimum": [minimum], "Cap": [cap], "Disposition": [BLOCK]}
            )
            for name, (minimum, cap) in LIMITS.items()
        },
        "Risk_Monitor": frame[["security", "volatility", "drawdown", "bear_gap"]],
        "Backtest": pd.DataFrame(
            {"Status": ["BLOCKED • No historical index membership or execution series"]}
        ),
        "Data_Quality": prices.groupby("security")
        .size()
        .reset_index(name="Sessions")
        .assign(quarters=8, status="PASS • synthetic only"),
        "Sources": REGISTRY,
        "Definitions": pd.DataFrame(
            {
                "Metric": [
                    "Basis",
                    "Momentum",
                    "Volatility",
                    "Scenarios",
                    "Discount",
                    "Scores",
                    "Missing",
                ],
                "Method": [
                    BASIS,
                    "252-session adjusted return",
                    "Daily sample deviation × √252",
                    str(settings.scenarios),
                    "5 years, WACC 10%, perpetual growth 2%",
                    "Cross-sectional percentile blend. See METHODOLOGY.md",
                    "Consensus, benchmark and guidance unavailable",
                ],
            }
        ),
        "Run_Log": pd.DataFrame(tasks, columns=["Role", "State", "Mandate"]),
        "Prices": history,
    }
    with xlsxwriter.Workbook(
        path, {"strings_to_formulas": False, "strings_to_urls": False}
    ) as book:
        title = book.add_format(
            {
                "bg_color": "#10243A",
                "font_color": "white",
                "bold": True,
                "font_size": 14,
                "indent": 1,
                "valign": "vcenter",
            }
        )
        bar = book.add_format(
            {
                "bg_color": "#173957",
                "font_color": "white",
                "bold": True,
                "indent": 1,
                "valign": "vcenter",
            }
        )
        card = book.add_format(
            {
                "bg_color": "#E4F4F2",
                "font_color": "#12645D",
                "bold": True,
                "font_size": 18,
                "align": "center",
                "valign": "vcenter",
            }
        )
        num = book.add_format({"num_format": "#,##0.00;(#,##0.00);0.00"})
        pct = book.add_format({"num_format": "0.00%;(0.00%);0.00%"})

        def sheet(name):
            s = book.add_worksheet(name)
            s.hide_gridlines(2)
            s.set_landscape()
            s.fit_to_pages(1, 0)
            s.set_footer("&LAegis Capital Intelligence&RInternal draft   &P")
            s.set_row(0, 32)
            s.set_row(1, 23)
            s.merge_range(
                "A1:H1", name.replace("_", " ") + "     /     " + LABEL, title
            )
            s.merge_range("A2:H2", "Snapshot   " + sid, bar)
            s.set_column("A:H", 17)
            return s

        read = sheet("Read_Me")
        dash = sheet("Executive_Dashboard")
        dash.activate()
        for i, line in enumerate(
            [
                "Five fictional issuers  /  31 March 2025  /  Model v1",
                "Internal education only. No investment advice or external use.",
                BASIS,
                "Filter Company Explorer by issuer. Prices are simulated weekday closes.",
                "No benchmark, consensus or guidance. No historical performance claims.",
            ]
        ):
            read.merge_range(3 + i, 0, 3 + i, 7, line)
        for i, name in enumerate(["Executive_Dashboard", *tables]):
            read.write_url(
                i + 10, 0, "internal:" + name + "!A1", string=name.replace("_", " ")
            )
        for j, (label, value) in enumerate(
            [
                ("Coverage", "5 / 5"),
                ("Positive momentum", str((frame.momentum > 0).sum()) + " / 5"),
                ("Median margin", f"{frame.margin.median():.1%}"),
                ("Portfolio", "BLOCKED"),
            ]
        ):
            dash.merge_range(3, j * 2, 3, j * 2 + 1, label, bar)
            dash.merge_range(4, j * 2, 4, j * 2 + 1, value, card)
        dash.set_row(4, 38)
        dash.merge_range("A7:H7", BLOCK, bar)
        dash.write_url("A26", "internal:Read_Me!A1", string="Open directory")
        for name, table in tables.items():
            s = sheet(name)
            s.freeze_panes(4, 1)
            s.write_url("A3", "internal:Read_Me!A1", string="Directory")
            columns = []
            for j, k in enumerate(table):
                fmt = (
                    pct
                    if k
                    in [
                        "margin",
                        "growth",
                        "yield_fcf",
                        "stability",
                        "momentum",
                        "volatility",
                        "drawdown",
                        "bear_gap",
                        "low_vol",
                        "Cap",
                    ]
                    else num
                    if table[k].dtype.kind == "f"
                    else None
                )
                columns.append({"header": k, "format": fmt})
                s.set_column(
                    j,
                    j,
                    max(
                        17,
                        len(k) + 4,
                        min(125, max(map(len, table[k].astype(str))) + 4)
                        if fmt is None
                        else 17,
                    ),
                )
            s.add_table(
                3,
                0,
                len(table) + 3,
                len(table.columns) - 1,
                {
                    "columns": columns,
                    "data": table.values.tolist(),
                    "style": "Table Style Medium 2",
                },
            )
            if name == "Sector_Analysis":
                s.conditional_format("B5:D9", {"type": "3_color_scale"})
        chart = book.add_chart({"type": "line"})
        for j, color in enumerate(
            ["#168A80", "#173957", "#5CA6E8", "#D28B24", "#A54959"], 1
        ):
            chart.add_series(
                {
                    "name": ["Prices", 3, j],
                    "categories": ["Prices", 4, 0, len(history) + 3, 0],
                    "values": ["Prices", 4, j, len(history) + 3, j],
                    "line": {"color": color, "width": 2},
                }
            )
        chart.set_title({"name": "Synthetic adjusted closes  /  USD"})
        chart.set_x_axis({"interval_unit": 42, "label_position": "low"})
        chart.set_legend({"position": "bottom"})
        chart.set_size({"width": 850, "height": 330})
        dash.insert_chart("A9", chart)


def report(path, frame, claims, sid):
    doc = Document()
    section = doc.sections[0]
    section.header.paragraphs[0].text = LABEL
    section.footer.paragraphs[
        0
    ].text = "ACI    /    Model v1    •    31 March 2025 UTC    /    Research only"
    doc.styles["Normal"].font.size = Pt(10)
    doc.styles["Heading 1"].font.color.rgb = RGBColor.from_string("173957")
    doc.add_heading(
        "Quarterly investment outlook"
        if len(frame) > 1
        else frame.iloc[0].security + "  /  Company review",
        0,
    )
    doc.add_paragraph("Five fictional securities form the research universe. " + BLOCK)
    doc.add_heading("Cash generation and valuation", 1)
    doc.add_paragraph(BASIS)
    table = doc.add_table(rows=0, cols=6)
    table.style = "Light Shading Accent 1"

    def row(values):
        for cell, value in zip(table.add_row().cells, values):
            cell.text = value

    row(["Evidence", "FCF", "Close", "Bear", "Base", "Bull"])
    for r in frame.itertuples():
        row(
            [
                r.evidence,
                *[f"{v:.2f}" for v in [r.fcf, r.price, r.Bear, r.Base, r.Bull]],
            ]
        )
    doc.add_paragraph(
        "Estimates use five years of annual cash flow growth at −4%, 4% or 9%, then 2% indefinitely. A 10% discount rate applies throughout. All rates are assumptions. A higher discount rate reduces the value of distant cash flows."
    )
    doc.add_heading("Investment committee review", 1)
    r = frame.sort_values("bear_gap").iloc[0]
    doc.add_paragraph(
        "Focus for review based on the lowest bear-case return in this table. ["
        + r.evidence
        + "]"
    )
    for c in claims:
        if c.issuer_id == r.issuer:
            doc.add_paragraph(
                c.kind.title() + "  •  " + c.text + " [" + r.evidence + "]"
            )
    doc.add_paragraph(
        "Evidence IDs map to Universe_Screener and evidence.jsonl. Financials cover 2024. No benchmark or consensus available. Conflicts not provided. Internal educational draft only."
    )
    doc.add_paragraph("Snapshot  " + sid)
    doc.save(path)


def quarterly(path, prices, frame, sid):
    """Compare unweighted individual Q1 moves against the prior year-end close."""
    panel = prices.pivot(index="session", columns="security", values="adjusted")
    first = panel.loc["2024-12-31"]
    last = panel.loc["2025-03-31"]
    with xlsxwriter.Workbook(
        path, {"strings_to_urls": False, "strings_to_formulas": False}
    ) as book:
        s = book.add_worksheet("Quarterly_Review")
        s.hide_gridlines(2)
        s.set_column("A:F", 19)
        heading = book.add_format(
            {
                "bg_color": "#10243A",
                "font_color": "white",
                "bold": True,
                "valign": "vcenter",
                "indent": 1,
            }
        )
        s.set_row(0, 32)
        s.merge_range("A1:F1", LABEL + "    /    Quarter in review", heading)
        s.merge_range("A2:F2", sid)
        s.merge_range(
            "A4:F4",
            "Adjusted closes in USD   /   Fiscal 2024 growth and Q1 2025 market returns",
        )
        num = book.add_format({"num_format": "0.00"})
        pct = book.add_format({"num_format": "0.0%;(0.0%)"})
        rows = [
            [
                r.evidence,
                r.sector,
                first[r.security],
                last[r.security],
                last[r.security] / first[r.security] - 1,
                r.growth,
            ]
            for r in frame.itertuples()
        ]
        s.add_table(
            "A6:F11",
            {
                "columns": [
                    {"header": k, "format": fmt}
                    for k, fmt in zip(
                        [
                            "Evidence",
                            "Sector",
                            "Dec 31",
                            "Mar 31",
                            "Q1 return",
                            "Sales growth",
                        ],
                        [None, None, num, num, pct, pct],
                    )
                ],
                "data": rows,
            },
        )
        s.freeze_panes(6, 1)
        s.merge_range(
            "A13:F13",
            "No benchmark or attribution available. Simulated observations only.",
        )
        chart = book.add_chart({"type": "column"})
        chart.add_series(
            {
                "categories": "=Quarterly_Review!$B$7:$B$11",
                "values": "=Quarterly_Review!$E$7:$E$11",
                "fill": {"color": "#168A80"},
            }
        )
        chart.set_title({"name": "Q1 return by sector  /  One security each"})
        chart.set_legend({"none": True})
        s.insert_chart("A15", chart)
