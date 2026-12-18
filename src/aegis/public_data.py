"""Public filing facts only. No ratings, estimates, index claims or internal reports."""

import gzip
import hashlib
import json
import math
import re
from datetime import UTC, date, datetime
from pathlib import Path

import pandas as pd
from defusedxml import ElementTree

from .company import cover_shares, profile, trailing
from .public_sources import ISSUERS, endpoints

SALES = "RevenueFromContractWithCustomerExcludingAssessedTax"
FLOWS = {
    "sales": SALES,
    "gross": "GrossProfit",
    "op": "OperatingIncomeLoss",
    "profit": "NetIncomeLoss",
    "eps": "EarningsPerShareDiluted",
    "ocf": "NetCashProvidedByUsedInOperatingActivities",
    "capex": "PaymentsToAcquirePropertyPlantAndEquipment",
    "dividends": "PaymentsOfDividends",
    "buybacks": "PaymentsForRepurchaseOfCommonStock",
    "interest": "InterestIncomeExpenseNet",
    "fees": "NoninterestIncome",
}
STOCKS = {
    "balanceTotal": "LiabilitiesAndStockholdersEquity",
    "assets": "Assets",
    "liabilities": "Liabilities",
    "equity": "StockholdersEquity",
    "totalEquity": "StockholdersEquityIncludingPortionAttributableToNoncontrollingInterest",
    "cash": "CashAndCashEquivalentsAtCarryingValue",
    "currentAssets": "AssetsCurrent",
    "currentDebt": "LiabilitiesCurrent",
    "debt": "LongTermDebtNoncurrent",
    "inventory": "InventoryNet",
}
# Issuer-specific consolidated sales and capital investment definitions.
TOTAL_REVENUE = {
    "NVDA",
    "KO",
    "GOOGL",
    "WMT",
    "TSLA",
    "NFLX",
    "PEP",
    "ADBE",
    "QCOM",
    "IBM",
    "PG",
    "MCD",
    "SBUX",
    "DIS",
    "T",
    "VZ",
    "PFE",
    "MRK",
    "LLY",
    "ABBV",
    "CAT",
    "DE",
    "GM",
    "LMT",
    "BA",
    "APD",
    "EOG",
    "ACN",
    "UBER",
    "SYK",
    "BKNG",
    "MA",
}
REVENUE_TRANSITIONS = {"GOOGL", "NVDA", "CMCSA", "PFE", "AMGN", "UNP", "RTX"}
PRODUCTIVE_ASSETS = {"AMZN", "NVDA", "CVX", "PEP", "HD", "QCOM", "T", "LMT", "SHW", "F"}
SHORT_QUARTERS = {"COST", "PEP"}

TENORS = [
    "1MONTH",
    "3MONTH",
    "6MONTH",
    "1YEAR",
    "2YEAR",
    "3YEAR",
    "5YEAR",
    "7YEAR",
    "10YEAR",
    "20YEAR",
    "30YEAR",
]
ACCESSION = re.compile(r"\d{10}-\d{2}-\d{6}", re.ASCII)


def iso(s):
    return date.fromisoformat(s)


def treasury(body, year, cutoff):
    """Par yields in percentage points, not decimals. No interpolation."""
    try:
        root = ElementTree.fromstring(body, forbid_dtd=True)
    except (ElementTree.ParseError, ValueError, LookupError):
        raise ValueError("Invalid Treasury XML") from None
    records = []
    for entry in root.findall(".//{*}properties"):
        values = {x.tag.split("}")[-1]: x.text for x in entry}
        if not values.get("NEW_DATE"):
            raise ValueError("Missing Treasury observation date")
        day = iso(values["NEW_DATE"][:10])
        if day.year != year or day > cutoff:
            raise ValueError("Unexpected observation date")
        values = [
            float(values["BC_" + k]) if values.get("BC_" + k) else None for k in TENORS
        ]
        if any(x is not None and not math.isfinite(x) for x in values):
            raise ValueError("Invalid yield")
        records.append([str(day), *values])
    return records


def submissions(symbol, payload, cutoff, *, cik=None):
    if (
        payload["cik"] != (cik or ISSUERS[symbol][0])
        or symbol not in payload["tickers"]
    ):
        raise ValueError("Security mapping mismatch")
    r = payload["filings"]["recent"]
    result = {}
    for i, form in enumerate(r["form"]):
        if form not in ("10-Q", "10-K", "10-K/A", "10-Q/A"):
            continue
        stamp = datetime.fromisoformat(r["acceptanceDateTime"][i])
        if stamp.tzinfo is None:
            raise ValueError("Acceptance timezone missing")
        if stamp > cutoff:
            continue
        acc = r["accessionNumber"][i]
        if not ACCESSION.fullmatch(acc) or acc in result:
            raise ValueError("Invalid filing ID")
        result[acc] = {
            "id": acc,
            "form": form,
            "end": iso(r["reportDate"][i]).isoformat(),
            "filed": iso(r["filingDate"][i]).isoformat(),
            "accepted": stamp.astimezone(UTC).isoformat(),
        }
    return result


def statement_tags(symbol):
    """Shared concept candidates for source extraction and cached evidence review."""
    tags = FLOWS | STOCKS
    if symbol in PRODUCTIVE_ASSETS:
        tags["capex"] = "PaymentsToAcquireProductiveAssets"
    if symbol == "JPM":
        tags["sales"] = "RevenuesNetOfInterestExpense"
    if symbol in TOTAL_REVENUE:
        tags["sales"] = "Revenues"
    if symbol == "TJX":
        tags["sales"] = "RevenueFromContractWithCustomerIncludingAssessedTax"
    if symbol in REVENUE_TRANSITIONS:
        tags["salesAlt"] = SALES if tags["sales"] == "Revenues" else "Revenues"
    if symbol in {
        "TSLA",
        "F",
        "DE",
        "GM",
        "LIN",
        "ACN",
        "UBER",
        "LRCX",
        "MU",
        "SNPS",
        "TMO",
    }:
        tags["redeemable"] = "RedeemableNoncontrollingInterestEquityCarryingAmount"
        tags["temporaryParent"] = "TemporaryEquityCarryingAmountAttributableToParent"
    if symbol == "MU":
        tags["redeemable"] = (
            "RedeemableNoncontrollingInterestEquityPreferredCarryingAmount"
        )
    if symbol == "RTX":
        tags["temporaryTotal"] = (
            "TemporaryEquityCarryingAmountIncludingPortionAttributableToNoncontrollingInterests"
        )
    if symbol in {"CAT", "F", "BKNG"}:
        tags["profit"] = "NetIncomeLossAvailableToCommonStockholdersBasic"
    if symbol in {"TGT", "TMO"}:
        tags["profitAlt"] = "NetIncomeLossAvailableToCommonStockholdersBasic"
    return tags


def extract(symbol, payload, filings, cutoff, *, cik=None):
    """Group by original accession. Exclude comparative prior periods in later filings."""
    if int(payload["cik"]) != int(cik or ISSUERS[symbol][0]):
        raise ValueError("Company Facts CIK mismatch")
    tags = statement_tags(symbol)
    stocks = tags.keys() - FLOWS.keys() - {"salesAlt", "profitAlt"}
    durations = (
        {"FY": 365, "Q2": 168, "Q3": 252}
        if symbol in SHORT_QUARTERS
        else {"FY": 365, "Q2": 182, "Q3": 273}
    )
    rows = []
    for key, tag in tags.items():
        unit = "USD/shares" if key == "eps" else "USD"
        for item in (
            payload["facts"]["us-gaap"].get(tag, {}).get("units", {}).get(unit, [])
        ):
            if item["form"] not in ("10-K", "10-Q") or item["fp"] not in (
                "FY",
                "Q1",
                "Q2",
                "Q3",
            ):
                continue
            acc = item["accn"]
            if not ACCESSION.fullmatch(acc):
                raise ValueError("Invalid accession")
            end = iso(item["end"])
            filed = iso(item["filed"])
            if (
                end.year < cutoff.year - 7
                or filed > cutoff.date()
                or not 0 <= (filed - end).days <= 125
            ):
                continue
            # Ignore misdated archive comparatives whose accession year is later.
            if int(acc[11:13]) > filed.year % 100:
                continue
            filing = filings.get(acc)
            if filing and (
                filing["end"] != str(end)
                or filing["form"] != item["form"]
                or filing["filed"] != str(filed)
            ):
                continue
            # AT&T has duplicate original filings in Q1 2019, outside the published window.
            if symbol == "T" and end < date(2020, 1, 1):
                continue
            if not filing and filed >= min(iso(f["filed"]) for f in filings.values()):
                continue
            if (item["form"] == "10-K") != (item["fp"] == "FY"):
                continue
            days = (end - iso(item["start"])).days + 1 if "start" in item else 0
            if key in stocks and "start" not in item:
                kind = "point"
            elif key not in stocks and 80 <= days <= 100 and item["fp"] != "FY":
                kind = "quarter"
            elif (
                key not in stocks
                and durations.get(item["fp"], 0) in range(days - 12, days + 13)
                and days > 100
            ):
                kind = "ytd"
            else:
                continue
            value = item["val"]
            if (
                type(value) not in (int, float)
                or not math.isfinite(value)
                or abs(value) > 2**53
            ):
                raise ValueError("Invalid financial value")
            rows.append(
                (
                    acc,
                    str(end),
                    str(filed),
                    item["form"],
                    item["fp"],
                    kind,
                    key,
                    item.get("start"),
                    value,
                )
            )
    frame = pd.DataFrame(
        rows,
        columns=[
            "acc",
            "period",
            "filed",
            "form",
            "fp",
            "kind",
            "metric",
            "start",
            "amount",
        ],
    ).drop_duplicates()
    # Older submissions may be archived. Keep only the latest fiscal end per accession.
    frame = frame[frame.period == frame.groupby("acc").period.transform("max")]
    if frame.empty or frame.duplicated(["acc", "kind", "metric"]).any():
        raise ValueError(f"{symbol} missing or conflicting facts")
    return frame, tags


def calculate(row, bank):
    if row["sales"] <= 0 or row["assets"] <= 0:
        raise ValueError("Invalid denominator")
    for key in ("gross", "op", "profit"):
        if key in row:
            row[key + "Margin"] = round(row[key] / row["sales"] * 100, 5)
    if not bank and "ocf" in row and "capex" in row:
        if row["capex"] < 0:
            raise ValueError("Invalid capex sign")
        row["fcf"] = row["ocf"] - row["capex"]
        row["fcfMargin"] = round(row["fcf"] / row["sales"] * 100, 5)
    if row.get("currentDebt", 0) > 0 and "currentAssets" in row:
        row["currentRatio"] = round(row["currentAssets"] / row["currentDebt"], 5)


def periods(frame, symbol, filings):
    """Keep fiscal chronology. Derive additive Q4 and discrete YTD differences only."""
    annual = []
    quarters = []
    previous = None
    amended = {f["end"] for f in filings.values() if f["form"].endswith("/A")}
    for period, batch in frame.groupby("period", sort=True):
        if batch.acc.nunique() != 1:
            raise ValueError(f"{symbol} duplicate original filing")
        first = batch.iloc[0]

        def values(kind, batch=batch):
            data = batch[batch.kind == kind]
            if data.start.nunique() > 1:
                raise ValueError("Conflicting statement periods")
            return dict(zip(data.metric, data.amount))

        point = values("point")
        fp = first.fp
        flow = values("ytd" if fp != "Q1" else "quarter")
        common = symbol in {"CAT", "F", "BKNG"} or (
            "profit" not in flow and "profitAlt" in flow
        )
        if "profitAlt" in flow:
            flow.setdefault("profit", flow.pop("profitAlt"))
        alternate = "sales" not in flow and "salesAlt" in flow
        if "salesAlt" in flow:
            flow.setdefault("sales", flow.pop("salesAlt"))
        if (
            "assets" not in point
            or not ({"equity", "totalEquity"} & point.keys())
            or not {"sales", "profit"} <= flow.keys()
        ):
            continue
        total = point.get("totalEquity", point.get("equity"))
        if "liabilities" not in point and point.get("balanceTotal") != point["assets"]:
            raise ValueError("Missing balance sheet check")
        if (
            "liabilities" in point
            and abs(
                point["assets"]
                - point["liabilities"]
                - total
                - point.get("redeemable", 0)
                - point.get("temporaryParent", 0)
                - point.get("temporaryTotal", 0)
            )
            > 1_000_000
        ):
            raise ValueError(f"{symbol} balance mismatch {period}")
        start = batch.loc[
            batch.kind == ("quarter" if fp == "Q1" else "ytd"), "start"
        ].iloc[0]
        info = {
            "salesAlt": alternate,
            **({"commonIncome": True} if common else {}),
            "end": period,
            "id": first.acc,
            "filed": first.filed,
            "form": first.form,
            "accepted": filings.get(first.acc, {}).get("accepted"),
            "amended": period in amended,
            **point,
        }
        if fp == "FY":
            annual.append({**info, "label": "FY", "start": start, **flow})
        quarter = values("quarter")
        if "profitAlt" in quarter:
            quarter.setdefault("profit", quarter.pop("profitAlt"))
        if "salesAlt" in quarter:
            quarter.setdefault("sales", quarter.pop("salesAlt"))
        derived = []
        prior_id = None
        # 12-week Q1–Q3 yield a 16- or 17-week residual in 52/53-week years.
        long_q4 = symbol in SHORT_QUARTERS and fp == "FY"
        min_days, max_days = (112, 119) if long_q4 else (80, 100)
        if (
            previous
            and previous["start"] == start
            and previous["fp"] == {"FY": "Q3", "Q3": "Q2", "Q2": "Q1"}.get(fp)
            and not previous["amended"]
            and not info["amended"]
            and min_days <= (iso(period) - iso(previous["end"])).days <= max_days
        ):
            for metric, value in flow.items():
                if (
                    metric != "eps"
                    and metric not in quarter
                    and metric in previous["flow"]
                ):
                    quarter[metric] = value - previous["flow"][metric]
                    derived.append(metric)
                    prior_id = previous["id"]
        if {"sales", "profit"} <= quarter.keys():
            quarters.append(
                {
                    **info,
                    "label": "Q4" if fp == "FY" else fp,
                    "derived": derived,
                    "priorId": prior_id,
                    **quarter,
                }
            )
        previous = {**info, "start": start, "fp": fp, "flow": flow}
    # A change in presentation can break additivity across original filings.
    # Keep reported amounts, mark the break, and suppress affected growth rates.
    for year in annual:
        parts = [q for q in quarters if year["start"] <= q["end"] <= year["end"]]
        if len(parts) == 4:
            for key in ("sales", "profit", "ocf", "capex"):
                if key in year and all(key in q for q in parts):
                    residual = year[key] - sum(q[key] for q in parts)
                    if abs(residual) > 1_000_000:
                        for record in [year, *parts]:
                            record.setdefault("breaks", {})[key] = residual
    for series in (annual, quarters):
        for i, row in enumerate(series):
            calculate(row, symbol == "JPM")
            prior = next(
                (
                    x
                    for x in reversed(series[:i])
                    if x["label"] == row["label"]
                    and 350 <= (iso(row["end"]) - iso(x["end"])).days <= 380
                ),
                None,
            )
            if prior and not any(r.get("breaks") or r["amended"] for r in (prior, row)):
                for key in ("sales", "profit", "fcf"):
                    if key == "profit" and row.get("commonIncome") != prior.get(
                        "commonIncome"
                    ):
                        continue
                    if key in row and prior.get(key, 0) > 0:
                        row[key + "Growth"] = round(
                            100 * (row[key] / prior[key] - 1), 5
                        )
    if len(annual) < 5 or len(quarters) < 12:
        raise ValueError(f"{symbol} insufficient history {len(annual)} {len(quarters)}")
    return annual[-6:], quarters[-20:]


def _public_sources(manifest: Path) -> tuple[dict, datetime]:
    """Only publish the three public fields, even for annotated local manifests."""
    raw = json.loads(manifest.read_text())
    if not isinstance(raw, dict) or not raw:
        raise ValueError("Invalid manifest")
    try:
        stamps = {k: datetime.fromisoformat(v["retrieved"]) for k, v in raw.items()}
    except (KeyError, ValueError, TypeError):
        raise ValueError("Invalid source timestamp") from None
    if any(stamp.tzinfo is None for stamp in stamps.values()):
        raise ValueError("Invalid source timestamp")
    cutoff = max(stamps.values())
    allowed = endpoints(cutoff.year)
    if set(allowed) != set(raw) or cutoff > datetime.now(UTC):
        raise ValueError("Invalid manifest")
    refs = {}
    for key, ref in raw.items():
        sha = ref.get("sha256")
        if (
            ref.get("url") != allowed[key]
            or not isinstance(sha, str)
            or not re.fullmatch("[0-9a-f]{64}", sha)
        ):
            raise ValueError("Invalid source")
        refs[key] = {
            "url": allowed[key],
            "sha256": sha,
            "retrieved": stamps[key].isoformat(),
        }
    return refs, cutoff


def build(manifest: Path) -> dict:
    refs, cutoff = _public_sources(manifest)

    def read(key):
        sha = refs[key]["sha256"]
        body = gzip.decompress((manifest.parent / (sha + ".gz")).read_bytes())
        if hashlib.sha256(body).hexdigest() != sha:
            raise ValueError("Checksum mismatch")
        return body

    rates = sorted(
        row
        for y in [cutoff.year - 1, cutoff.year]
        for row in treasury(read(str(y)), y, cutoff.date())
    )
    if (
        len({r[0] for r in rates}) != len(rates)
        or len(rates) < 250
        or (cutoff.date() - iso(rates[-1][0])).days > 7
        or None in rates[-1]
    ):
        raise ValueError("Incomplete or stale yield curve")
    issuers = []
    listing = json.loads(read("listing"))
    if listing["fields"] != ["cik", "name", "ticker", "exchange"]:
        raise ValueError("SEC listing schema changed")
    for symbol, (cik, name, sector) in ISSUERS.items():
        match = [r for r in listing["data"] if r[2] == symbol]
        if (
            len(match) != 1
            or int(match[0][0]) != int(cik)
            or match[0][3] not in ("NYSE", "Nasdaq")
        ):
            raise ValueError("SEC listed issuer changed: " + symbol)
        payload = json.loads(read(symbol + "-sub"))
        filings = submissions(symbol, payload, cutoff)
        facts = json.loads(read(symbol + "-facts"))
        frame, tags = extract(symbol, facts, filings, cutoff)
        annual, quarters = periods(frame, symbol, filings)
        latest = quarters[-1]["end"]
        lag = (
            latest < max(f["end"] for f in filings.values())
            or (cutoff.date() - iso(latest)).days > 155
        )
        issuers.append(
            {
                "symbol": symbol,
                "exchange": match[0][3],
                "name": name,
                "sector": sector,
                "cik": cik,
                "tags": tags,
                "annual": annual,
                "quarterly": quarters,
                "lag": lag,
                "profile": profile(symbol, payload, cutoff, ACCESSION),
                "ttm": trailing(quarters, lag),
                "coverShares": cover_shares(facts["facts"], quarters[-1])
                if not lag
                else None,
                "filings": sorted(
                    filings.values(), key=lambda f: f["accepted"], reverse=True
                )[:12],
            }
        )
        frame.to_parquet(
            manifest.parent / (manifest.stem + "-" + symbol + ".parquet"), index=False
        )
    return {
        "asOf": cutoff.isoformat(),
        "sources": refs,
        "issuers": issuers,
        "tenors": TENORS,
        "rates": rates,
    }


def export(manifest: Path, destination: Path):
    import duckdb

    data = build(manifest)
    encoded = json.dumps(data, allow_nan=False, separators=(",", ":"))
    # Cross-check filing keys and financial data independently in SQL before publication.
    with duckdb.connect() as db:
        rows = pd.DataFrame(
            [
                dict(r, symbol=c["symbol"])
                for c in data["issuers"]
                for r in c["quarterly"]
            ]
        )
        db.register("observations", rows)
        count, bad = db.execute("""
            select count(distinct (symbol, "end")),
            count(*) filter(where abs(profitMargin - profit / sales * 100)>0.00001
            or abs(fcf - (ocf - capex)) > 0.01 or "end" > filed)
            from observations
        """).fetchone()
        if bad or count != len(rows):
            raise ValueError("Quarterly reconciliation failed")
    destination.parent.mkdir(parents=True, exist_ok=True)
    tmp = destination.with_suffix(".tmp")
    tmp.write_text(encoded)
    tmp.replace(destination)
    print(
        f"{len(data['issuers'])} issuers, {len(rows)} quarters, {len(data['rates'])} curves"
    )
