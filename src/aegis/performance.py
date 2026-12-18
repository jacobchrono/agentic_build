"""Historical performance from one inspected warehouse capture. No estimates."""

from collections import defaultdict
from datetime import timedelta

from .financial import compare, iso, stamp, statement_inputs
from .valuation import restriction, statements

PILOT = ("MSFT", "AAPL", "PFE")
MODEL = "historical-1"
FLOWS = ("sales", "gross", "op", "profit", "ocf", "capex", "fcf")
BALANCES = (
    "cash",
    "currentAssets",
    "currentDebt",
    "assets",
    "liabilities",
    "debt",
    "equity",
)
# Name, numerator, denominator, scale. Ratios always use unrounded inputs.
RATIOS = {
    "gross_margin_pct": ("gross", "sales", 100),
    "operating_margin_pct": ("op", "sales", 100),
    "net_margin_pct": ("profit", "sales", 100),
    "ocf_margin_pct": ("ocf", "sales", 100),
    "fcf_margin_pct": ("fcf", "sales", 100),
    "capex_to_sales_pct": ("capex", "sales", 100),
    "cash_conversion_x": ("ocf", "profit", 1),
    "current_ratio_x": ("currentAssets", "currentDebt", 1),
    "liabilities_to_assets_pct": ("liabilities", "assets", 100),
}
DEFINITIONS = {
    **{
        key: f"{a} / {b}" + (" × 100" if scale == 100 else "")
        for key, (a, b, scale) in RATIOS.items()
    },
    "fcf": "Operating cash flow less positive investment outlay",
    "sales_growth_pct": "100 × (sales / comparable prior sales − 1)",
    "fcf_growth_pct": "100 × (FCF / positive comparable prior FCF − 1)",
    "net_margin_change_pp": "Net margin less comparable prior net margin in percentage points",
    "asset_turnover_x": "Annual or trailing sales / mean opening and closing assets",
    "roa_pct": "100 × annual or trailing profit / mean opening and closing assets",
}


def fiscal_review(company):
    """One finding per fiscal year and discrepancy, even if five periods are affected."""
    findings = []
    q = company["quarterly"]
    for y in company["annual"]:
        parts = [r for r in q if y["start"] <= r["end"] <= y["end"]]
        identity = {
            "year_end": y["end"],
            "annual_id": y["id"],
            "quarter_ids": [r["id"] for r in parts],
        }
        if [r["label"] for r in parts] != ["Q1", "Q2", "Q3", "Q4"] or parts[-1][
            "end"
        ] != y["end"]:
            missing = [
                k
                for k in ("Q1", "Q2", "Q3", "Q4")
                if not any(r["label"] == k for r in parts)
            ]
            findings.append(
                identity
                | {
                    "rule": "incomplete fiscal window",
                    "missing": missing,
                    "outside_history": y["end"] < q[0]["end"],
                    "annual_amended": y["amended"],
                    "amendment_ids": [
                        f["id"]
                        for f in company["filings"]
                        if f["end"] == y["end"] and f["form"] == "10-K/A"
                    ],
                }
            )
            continue
        for key in FLOWS:
            missing = [r["label"] for r in parts if key not in r]
            if key in y and missing:
                findings.append(
                    identity | {
                        "rule": "missing quarterly inputs",
                        "field": key,
                        "missing": missing,
                        "annual_usd": y[key],
                        "amended_periods": [r["end"] for r in parts if r["amended"]],
                    }
                )
                continue
            if key in y:
                total = sum(r[key] for r in parts)
                residual = y[key] - total
                if not compare(residual, 0):
                    bridge = {}
                    if key == "fcf" and all(
                        field in row for row in [y, *parts] for field in ("ocf", "capex")
                    ):
                        bridge["component_differences_usd"] = {
                            field: y[field] - sum(q[field] for q in parts)
                            for field in ("ocf", "capex")
                        }
                    findings.append(
                        identity | bridge
                        | {
                            "rule": "annual difference",
                            "field": key,
                            "annual_usd": y[key],
                            "quarter_sum_usd": total,
                            "difference_usd": residual,
                        }
                    )
    return findings


def diagnostics(company, capture):
    coverage = company["coverage"]
    rows = company["annual"] + company["quarterly"]
    amended = {r["end"] for r in rows if r["amended"]}
    findings = fiscal_review(company)
    reasons = list(coverage["withheld"])
    sector = restriction(coverage)
    if sector:
        reasons.append(sector)
    if capture != "within window" or coverage["statement"] != "within window":
        reasons.append("stale capture or statement")
    recent = company["quarterly"][-8:]
    recent_ids = {q["id"] for q in recent}
    holds = sorted(
        {
            "annual difference: " + issue["field"]
            for issue in findings
            if issue["rule"] == "annual difference"
            and recent_ids.intersection(issue["quarter_ids"])
        }
    )
    if len({r["salesAlt"] for r in recent[-4:]}) > 1:
        holds.append("mixed revenue definitions")
    return {
        "withheld": reasons,
        "trailing_holds": holds,
        "quarterly_missing": {k: n for k, n in coverage["missing"].items() if n},
        "unknown_acceptance": sorted({r["id"] for r in rows if not r["accepted"]}),
        "amendments": [
            {
                "end": day,
                "filings": [
                    f["id"]
                    for f in company["filings"]
                    if f["end"] == day and f["form"].endswith("/A")
                ],
            }
            for day in sorted(amended)
        ],
        "fiscal_review": findings,
        "exceptions": company["quality"],
    }


def _ratios(values, prior, opening, same_sales, same_profit):
    metrics = {}
    missing = {}

    def divide(key, a, b, scale=1):
        if a is None or b is None:
            missing[key] = "missing input"
        elif b <= 0:
            missing[key] = "nonpositive denominator"
        metrics[key] = None if key in missing else scale * a / b

    for key, (a, b, scale) in RATIOS.items():
        divide(key, values[a], values[b], scale)
        if metrics[key] is None and (values[a] is None or values[b] is None):
            missing[key] = "missing " + ", ".join(
                k for k in (a, b) if values[k] is None
            )
    divide("fcf_growth_pct", values["fcf"], prior["fcf"] if prior else None, 100)
    if metrics["fcf_growth_pct"] is not None:
        metrics["fcf_growth_pct"] -= 100
    if opening is not None and values["assets"] is not None:
        avg = (opening + values["assets"]) / 2
        divide("roa_pct", values["profit"], avg, 100)
        divide("asset_turnover_x", values["sales"], avg)
    else:
        for key in ("roa_pct", "asset_turnover_x"):
            metrics[key] = None
            missing[key] = (
                "requires annual or trailing window with eligible opening assets"
            )
    for key in ("sales_growth_pct", "net_margin_change_pp"):
        metrics[key] = None
        if not prior or not same_sales or not prior["sales"] or prior["sales"] <= 0:
            missing[key] = "no comparable prior sales"
        elif key == "sales_growth_pct":
            metrics[key] = 100 * (values["sales"] / prior["sales"] - 1)
        elif (
            not same_profit
            or prior["profit"] is None
            or metrics["net_margin_pct"] is None
        ):
            missing[key] = "missing or incompatible profit"
        else:
            metrics[key] = (
                metrics["net_margin_pct"] - 100 * prior["profit"] / prior["sales"]
            )
    return {
        k: round(v, 5) if v is not None else None for k, v in metrics.items()
    }, missing


def _values(rows):
    """Aggregate only additive flows. Restrict differences to comparable concepts."""
    result = {k: rows[-1].get(k) for k in BALANCES}
    for k in FLOWS:
        result[k] = sum(r[k] for r in rows) if all(k in r for r in rows) else None
    if len({r.get("commonIncome", False) for r in rows}) > 1:
        result["profit"] = None
    if result["fcf"] is not None and (
        result["ocf"] is None
        or result["capex"] is None
        or abs(result["fcf"] - (result["ocf"] - result["capex"])) > 0.01
    ):
        raise ValueError("FCF reconciliation failed")
    return result


def _period(rows, prior, blocks, *, trailing=False, bridge=None):
    last = rows[-1]
    label = "TTM" if trailing else last["label"]
    start = last.get("start")
    if trailing:
        start = str(iso(prior[-1]["end"]) + timedelta(days=1))
    out = {
        "label": label,
        "start": start,
        "end": last["end"],
        "accessions": [r["id"] for r in rows],
        "prior_accessions": [r["id"] for r in prior],
        "blocked": sorted(set(blocks)),
    }
    if blocks:
        return out
    values = _values(rows)
    if bridge is not None:
        for k in ("sales", "gross", "op", "profit", "ocf", "capex"):
            if bridge[k] != values[k]:
                raise ValueError("statement bridge mismatch: " + k)
    prior_values = _values(prior) if prior else None
    opening = prior[-1]["assets"] if prior and label in ("FY", "TTM") else None
    same_sales = len({r["salesAlt"] for r in rows + prior}) == 1
    same_profit = len({r.get("commonIncome", False) for r in rows + prior}) == 1
    ratios, reasons = _ratios(values, prior_values, opening, same_sales, same_profit)
    return out | {
        "usd": values,
        "ratios": ratios,
        "unavailable": reasons,
        "missing": [k for k, v in values.items() if v is None],
    }


def analyze_company(report, symbol):
    company = report["companies"][symbol]
    coverage = company["coverage"]
    review = diagnostics(company, report["capture"])
    reasons = review["withheld"]
    result = {
        "company": {
            k: coverage[k]
            for k in ("symbol", "name", "cik", "sector", "latest", "statement")
        },
        "sources": company["sources"],
        "review": review,
        "withheld": reasons,
    }
    if reasons:
        return result
    packet = statement_inputs(report, symbol)
    bridge = statements(packet)
    blocked = defaultdict(list)
    for e in company["quality"]:
        if e["level"] == "error" or e["rule"] == "availability":
            blocked[e["end"], e["label"]].append(e["rule"])
    failures = defaultdict(list)
    for issue in review["fiscal_review"]:
        if issue["rule"] == "annual difference":
            for acc in [issue["annual_id"], *issue["quarter_ids"]]:
                failures[acc].append("annual difference: " + issue["field"])

    def blockers(r):
        return blocked[r["end"], r["label"]] + failures[r["id"]]

    def history(rows):
        periods = []
        for i, row in enumerate(rows):
            prior = next(
                (
                    p
                    for p in reversed(rows[:i])
                    if p["label"] == row["label"]
                    and 350 <= (iso(row["end"]) - iso(p["end"])).days <= 380
                ),
                None,
            )
            comparable = [prior] if prior and not blockers(prior) else []
            periods.append(_period([row], comparable, blockers(row)))
        return periods

    recent = packet["quarters"]
    holds = review["trailing_holds"]
    ttm = _period(recent[-4:], recent[:4], holds, trailing=True, bridge=bridge)
    if not holds:
        check = coverage["ttm"]
        for key, field in (
            ("profitMargin", "net_margin_pct"),
            ("salesGrowth", "sales_growth_pct"),
            ("marginChange", "net_margin_change_pp"),
            ("roa", "roa_pct"),
        ):
            value = ttm["ratios"][field]
            if value is not None and (
                key not in check or abs(value - check[key]) > 1e-5
            ):
                raise ValueError("trailing ratio disagreement: " + field)
        if ttm["usd"]["fcf"] != check.get("fcf"):
            raise ValueError("trailing FCF disagreement")
    return result | {
        "annual": history(company["annual"]),
        "quarterly": history(company["quarterly"]),
        "ttm": ttm,
        "filings": [
            {
                k: r.get(k)
                for k in (
                    "id",
                    "form",
                    "label",
                    "end",
                    "filed",
                    "accepted",
                    "derived",
                    "priorId",
                    "salesAlt",
                    "commonIncome",
                )
            }
            for r in company["annual"] + company["quarterly"]
        ],
    }


def performance(report, symbol=None, *, issues=False):
    if stamp(report["captured"]) > stamp(report["cutoff"]):
        raise ValueError("capture later than cutoff")
    symbols = [symbol] if symbol else (sorted(report["companies"]) if issues else PILOT)
    if any(s not in report["companies"] for s in symbols):
        raise ValueError("symbol absent from capture")
    output = {
        k: report[k] for k in ("vintage", "transform", "captured", "cutoff", "capture")
    }
    output["model"] = MODEL
    if not issues:
        output["definitions"] = DEFINITIONS
    output["companies"] = {
        s: diagnostics(report["companies"][s], report["capture"])
        if issues
        else analyze_company(report, s)
        for s in symbols
    }
    return output
