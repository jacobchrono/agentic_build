"""Reviewed corporate domains and selected public facts from SEC submissions."""

import re
from datetime import UTC, date, datetime

DOMAINS = {
    "AAPL": "www.apple.com",
    "MSFT": "www.microsoft.com",
    "JPM": "www.jpmorganchase.com",
    "CVX": "www.chevron.com",
    "NVDA": "www.nvidia.com",
    "META": "about.meta.com",
    "AMZN": "www.aboutamazon.com",
    "KO": "www.coca-colacompany.com",
    "GOOGL": "abc.xyz",
    "JNJ": "www.jnj.com",
    "TSLA": "www.tesla.com",
    "WMT": "corporate.walmart.com",
    "COST": "www.costco.com",
    "NFLX": "about.netflix.com",
    "PEP": "www.pepsico.com",
    "HD": "corporate.homedepot.com",
    "AMD": "www.amd.com",
    "ORCL": "www.oracle.com",
    "CRM": "www.salesforce.com",
    "ADBE": "www.adobe.com",
    "INTC": "www.intel.com",
    "QCOM": "www.qualcomm.com",
    "TXN": "www.ti.com",
    "CSCO": "www.cisco.com",
    "IBM": "www.ibm.com",
    "PG": "us.pg.com",
    "MCD": "corporate.mcdonalds.com",
    "SBUX": "about.starbucks.com",
    "NKE": "about.nike.com",
    "LOW": "corporate.lowes.com",
    "TGT": "corporate.target.com",
    "DIS": "thewaltdisneycompany.com",
    "T": "about.att.com",
    "VZ": "www.verizon.com",
    "CMCSA": "corporate.comcast.com",
    "PFE": "www.pfizer.com",
    "MRK": "www.merck.com",
    "LLY": "www.lilly.com",
    "ABBV": "www.abbvie.com",
    "AMGN": "www.amgen.com",
    "CAT": "www.caterpillar.com",
    "DE": "www.deere.com",
    "HON": "www.honeywell.com",
    "UNP": "www.up.com",
    "UPS": "about.ups.com",
    "F": "corporate.ford.com",
    "GM": "www.gm.com",
    "LMT": "investors.lockheedmartin.com",
    "RTX": "www.rtx.com",
    "BA": "www.boeing.com",
    "COP": "www.conocophillips.com",
    "EOG": "www.eogresources.com",
    "SLB": "www.slb.com",
    "LIN": "www.linde.com",
    "APD": "investors.airproducts.com",
    "SHW": "corporate.sherwin-williams.com",
}


def profile(symbol, payload, cutoff, accession):
    """Only allow the selected public business fields and SEC item codes into Pages."""
    address = payload["addresses"]["business"]
    location = (
        address["city"].title()
        + ", "
        + (address["stateOrCountryDescription"] or address["stateOrCountry"])
    )
    sic = payload["sic"]
    description = payload["sicDescription"]
    if not re.fullmatch(r"[0-9]{4}", sic) or not all(
        re.fullmatch(r"[a-zA-Z0-9,. &()'-]{1,150}", s) for s in (location, description)
    ):
        raise ValueError(f"Unexpected business profile for {symbol}")
    reports = current_reports(payload, cutoff, accession)
    return {
        "website": "https://" + DOMAINS[symbol] + "/",
        "location": location,
        "sic": sic,
        "industry": description,
        "reports": reports,
    }


def trailing(quarters, lag=False):
    """Sum four quarterly flows only with a valid sequence and independent prior window."""
    if lag or len(quarters) < 8:
        return {}
    rows = quarters[-8:]
    ends = [date.fromisoformat(q["end"]) for q in rows]
    for i in range(1, 8):
        if not (
            80 <= (ends[i] - ends[i - 1]).days <= 119
            and rows[i]["label"] == "Q" + str(int(rows[i - 1]["label"][1]) % 4 + 1)
        ):
            return {}
    if any(not 350 <= (ends[i] - ends[i - 4]).days <= 380 for i in range(4, 8)):
        return {}

    def window(records):
        if any(r.get("amended") or r.get("breaks") for r in records):
            return {}
        result = {
            k: sum(q[k] for q in records)
            for k in ("sales", "profit", "ocf", "fcf")
            if all(k in q for q in records)
        }
        if len({r.get("commonIncome", False) for r in records}) != 1:
            result.pop("profit", None)
        if "profit" in result:
            result["profitMargin"] = 100 * result["profit"] / result["sales"]
        return result

    now = window(rows[4:])
    if not now:
        return {}
    prior = window(rows[:4])
    if prior:
        now["salesGrowth"] = 100 * (now["sales"] / prior["sales"] - 1)
        if (
            "profit" in now
            and "profit" in prior
            and rows[-1].get("commonIncome") == rows[-5].get("commonIncome")
        ):
            now["marginChange"] = now["profitMargin"] - prior["profitMargin"]
    if "profit" in now and not rows[-5].get("amended"):
        now["roa"] = 200 * now["profit"] / (rows[-1]["assets"] + rows[-5]["assets"])
    return {k: round(v, 5) for k, v in now.items()}


def cover_shares(facts: dict, quarter: dict):
    """Use one reported DEI cover-page count, never sum unresolved share classes."""
    if quarter["amended"] or quarter.get("breaks"):
        return None
    records = (
        facts.get("dei", {})
        .get("EntityCommonStockSharesOutstanding", {})
        .get("units", {})
        .get("shares", [])
    )
    matches = [
        r
        for r in records
        if r["accn"] == quarter["id"]
        and r["filed"] == quarter["filed"]
        and r["form"] == quarter["form"]
        and quarter["end"] <= r["end"] <= quarter["filed"]
    ]
    if len(matches) != 1:
        return None
    row = matches[0]
    count = row["val"]
    if type(count) is not int or not 0 < count < 2**53:
        raise ValueError("Invalid SEC share count")
    return {
        "value": count,
        "date": date.fromisoformat(row["end"]).isoformat(),
        "id": row["accn"],
    }


def current_reports(payload, cutoff, accession):
    reports = []
    recent = payload["filings"]["recent"]
    for i, form in enumerate(recent["form"]):
        if form not in ("8-K", "8-K/A"):
            continue
        stamp = datetime.fromisoformat(recent["acceptanceDateTime"][i])
        if stamp.tzinfo is None:
            raise ValueError("Missing current report timezone")
        if stamp > cutoff:
            continue
        filed = date.fromisoformat(recent["filingDate"][i])
        number = recent["accessionNumber"][i]
        codes = recent["items"][i].split(",") if recent["items"][i] else []
        if not accession.fullmatch(number) or not all(
            re.fullmatch(r"[0-9]+\.[0-9]{2}", k) for k in codes
        ):
            raise ValueError("Invalid current report")
        reports.append(
            {
                "id": number,
                "form": form,
                "filed": filed.isoformat(),
                "accepted": stamp.astimezone(UTC).isoformat(),
                "items": codes,
            }
        )
        if len(reports) == 8:
            break
    if len({r["id"] for r in reports}) != len(reports):
        raise ValueError("Duplicate current reports")
    return reports
