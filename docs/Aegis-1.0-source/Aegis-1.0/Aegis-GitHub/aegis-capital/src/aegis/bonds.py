"""Reproduce the public bond panel from a reviewed SEC fund report and Tesla Note 8.

This directory is separate from statement snapshots. A fund position does not
represent the issuer's outstanding principal or a current market quote.
"""

import argparse
import gzip
import hashlib
import io
import json
from datetime import date, datetime
from decimal import Decimal
from pathlib import Path

from defusedxml import ElementTree as ET

from .public_sources import ISSUERS, request

AS_OF = "2026-09-30"
BASE = "https://www.sec.gov/Archives/edgar/data/"
# Only these dated filings are accepted. Review issuer relationships before rolling.
SOURCES = {
    "fund": (
        "794105/000079410526000385/primary_doc.xml",
        "a049e5d6ef019699d77009edbe997b70f134edab32f5031a7657eaf37de10fd4",
    ),
    "TSLA": (
        "1318605/000162828026066775/tsla-20260930.htm",
        "693a805c18401cbec502bb0e705f53c104587ca3eb453ecd5d434ced063e82f7",
    ),
    "LIN": (
        "1707925/000162828026068079/lin-20260930.htm",
        "bfeee709f0a163d3e1d63989f103c925e4827efd16a5bed0fd26e2be5ea609b5",
    ),
    "SLB": (
        "87347/000119312526021017/slb-20251231.htm",
        "1f7e3ce604e340f01acf4e640824fc0ba7e8cf90be95b969cb26de0955f77bb0",
    ),
}
# Exact N-PORT issuer and legal entity identifier. Chevron's LEI is N/A
# in this filing. No prefix matching or implicit subsidiary consolidation.
ENTITIES = {
    "AAPL": ("Apple Inc", "HWUPKR0MPOU8FGXBT394"),
    "MSFT": ("Microsoft Corp", "INR2EJN1ERAN0W5ZP974"),
    "JPM": ("JPMorgan Chase & Co", "8I5DZWZKVSZI1NUHU748"),
    "CVX": ("Chevron Corp", "N/A"),
    "NVDA": ("NVIDIA Corp", "549300S4KLFTLO7GSQ80"),
    "META": ("Meta Platforms Inc", "BQ4BKCS1HXDV9HN80Z93"),
    "AMZN": ("Amazon.com Inc", "ZXTILKJKG63JELOEG630"),
    "KO": ("Coca-Cola Co/The", "UWJKFUJFZ02DKWI3RY53"),
    "GOOGL": ("Alphabet Inc", "5493006MHB84DD0ZWV18"),
    "JNJ": ("Johnson & Johnson", "549300G0CFPGEF6X2043"),
    "WMT": ("Walmart Inc", "Y87794H0US1R65VBXU25"),
    "COST": ("Costco Wholesale Corp", "29DX7H14B9S6O3FD6V18"),
    "NFLX": ("Netflix Inc", "549300Y7VHGU0I7CE873"),
    "PEP": ("PepsiCo Inc", "FJSUNZKFNQ5YPJ5OT455"),
    "HD": ("Home Depot Inc/The", "QEKMOTMBBKA8I816DO57"),
    "AMD": ("Advanced Micro Devices Inc", "R2I72C950HOYXII45366"),
    "ORCL": ("Oracle Corp", "1Z4GXXU7ZHVWFCD8TV52"),
    "CRM": ("Salesforce Inc", "RCGZFPDMRW58VJ54VR07"),
    "ADBE": ("Adobe Inc", "FU4LY2G4933NH2E1CP29"),
    "INTC": ("Intel Corp", "KNX4USFCNGPY45LOCE31"),
    "QCOM": ("QUALCOMM Inc", "H1J8DDZKZP6H7RWC0H53"),
    "TXN": ("Texas Instruments Inc", "WDJNR2L6D8RWOEB8T652"),
    "CSCO": ("Cisco Systems Inc", "549300LKFJ962MZ46593"),
    "IBM": ("International Business Machines Corp", "VGRQXHF3J8VDLUA7XE92"),
    "PG": ("Procter & Gamble Co/The", "2572IBTT8CCZW6AU4141"),
    "MCD": ("McDonald's Corp", "UE2136O97NLB5BYP9H04"),
    "SBUX": ("Starbucks Corp", "OQSJ1DU9TAOC51A47K68"),
    "NKE": ("NIKE Inc", "787RXPR0UX0O0XUXPZ81"),
    "LOW": ("Lowe's Cos Inc", "WAFCR4OKGSC504WU3E95"),
    "TGT": ("Target Corp", "8WDDFXB5T1Z6J0XC1L66"),
    "DIS": ("Walt Disney Co/The", "549300GZKULIZ0WOW665"),
    "T": ("AT&T Inc", "549300Z40J86GGSTL398"),
    "VZ": ("Verizon Communications Inc", "2S72QS2UO2OESLG6Y829"),
    "CMCSA": ("Comcast Corp", "51M0QTTNCGUN7KFCFZ59"),
    "PFE": ("Pfizer Inc", "765LHXWGK1KXCLTFYQ30"),
    "MRK": ("Merck & Co Inc", "4YV9Y5M8S0BRK1RP0397"),
    "LLY": ("Eli Lilly & Co", "FRDRIPF3EKNDJ2CQJL29"),
    "ABBV": ("AbbVie Inc", "FR5LCKFTG8054YNNRU85"),
    "AMGN": ("Amgen Inc", "62QBXGPJ34PQ72Z12S66"),
    "CAT": ("Caterpillar Inc", "WRJR7GS4GTRECRRTVX92"),
    "DE": ("Deere & Co", "PWFTNG3EI0Y73OXWDH08"),
    "HON": ("Honeywell International Inc", "ISRPG12PN4EIEOEMW547"),
    "UNP": ("Union Pacific Corp", "549300LMMRSZZCZ8CL11"),
    "UPS": ("United Parcel Service Inc", "D01LMJZU09ULLNCY6Z23"),
    "F": ("Ford Motor Co", "20S05OYHG0MQM4VUIC57"),
    "GM": ("General Motors Co", "54930070NSV60J38I987"),
    "LMT": ("Lockheed Martin Corp", "DPRBOZP0K5RM2YE8UU08"),
    "RTX": ("RTX Corp", "I07WOS4YJ0N7YRFE7309"),
    "BA": ("Boeing Co/The", "RVHJWBXLJ1RFUBSY1F30"),
    "COP": ("ConocoPhillips", "WPTL2Z3FIYTHSP5V2253"),
    "EOG": ("EOG Resources Inc", "XWTZDRYZPBUHIQBKDB46"),
    "SLB": ("Schlumberger Investment SA", "529900EZ29I5KXPV2J32"),
    "LIN": ("Linde Inc/CT", "ZU69GUVJQGZ6Z1UOOO79"),
    "APD": ("Air Products and Chemicals Inc", "7QEON6Y1RL5XR3R1W237"),
    "SHW": ("Sherwin-Williams Co/The", "Z15BMIOX8DDH0X2OBP21"),
}

NS = {"n": "http://www.sec.gov/edgar/nport"}


def fixed_bonds(payload):
    """Keep only long USD corporate fixed-rate debt with eligible future maturities."""
    entities = {v: k for k, v in ENTITIES.items()}
    if len(entities) != len(ENTITIES):
        raise ValueError("Ambiguous bond issuer")
    terms = {symbol: [] for symbol in ENTITIES}
    seen = set()
    checked = False
    for _, node in ET.iterparse(io.BytesIO(payload), events=("end",)):
        if node.tag == f"{{{NS['n']}}}genInfo":
            expected = {
                "regCik": "0000794105",
                "seriesId": "S000002564",
                "repPdDate": AS_OF,
            }
            if any(
                node.findtext("n:" + key, namespaces=NS) != v
                for key, v in expected.items()
            ):
                raise ValueError("Unexpected fund or holdings date")
            checked = True
        if node.tag != f"{{{NS['n']}}}invstOrSec":
            continue
        symbol = entities.get(
            (
                node.findtext("n:name", namespaces=NS),
                node.findtext("n:lei", namespaces=NS),
            )
        )
        if symbol:
            add_bond(terms[symbol], node, seen)
        node.clear()
    if not checked or not all(terms.values()):
        raise ValueError("Incomplete fund coverage")
    return {
        s: {"issuer": ENTITIES[s][0], "bonds": sorted(rows)}
        for s, rows in terms.items()
    }


def add_bond(rows, node, seen):
    def field(key):
        return node.findtext("n:" + key.replace("/", "/n:"), namespaces=NS)

    criteria = {
        "assetCat": "DBT",
        "issuerCat": "CORP",
        "payoffProfile": "Long",
        "curCd": "USD",
        "units": "PA",
        "debtSec/couponKind": "Fixed",
        "debtSec/isDefault": "N",
    }
    if any(field(key) != value for key, value in criteria.items()):
        return
    maturity = date.fromisoformat(field("debtSec/maturityDt"))
    if maturity <= date.fromisoformat(AS_OF):
        return
    # Check uniqueness in the raw source without republishing security identifiers.
    key = field("cusip")
    rate = Decimal(field("debtSec/annualizedRt"))
    restricted = field("isRestrictedSec")
    if (
        not key
        or key in seen
        or not rate.is_finite()
        or not 0 < rate <= 100
        or rate != rate.quantize(Decimal("0.001"))
        or restricted not in ("Y", "N")
    ):
        raise ValueError("Invalid or duplicate bond")
    seen.add(key)
    rows.append([maturity.isoformat(), float(rate), restricted == "Y"])


def note_groups(payload):
    """Extract the first (current period) Note 8 table, in USD millions."""
    root = ET.fromstring(payload)
    groups = []
    for table in root.iterfind(".//{*}table"):
        rows = [
            [
                " ".join(" ".join(cell.itertext()).split())
                for cell in tr
                if "".join(cell.itertext()).strip()
            ]
            for tr in table.iterfind(".//{*}tr")
        ]
        if not any(row and row[0] == "Automotive Asset-backed Notes" for row in rows):
            continue
        if not any("Unpaid Principal Balance" in row for row in rows):
            raise ValueError("Missing Tesla principal column")
        for row in rows:
            if not row or row[0] not in (
                "Automotive Asset-backed Notes",
                "Energy Asset-backed Notes",
            ):
                continue
            name, _, _, amount, _, rates, dates = row
            low, high = map(float, rates.removesuffix(" %").split(" - "))
            start, end = [
                datetime.strptime(s, "%B %Y").strftime("%Y-%m")
                for s in dates.split(" - ")
            ]
            principal = int(amount.replace(",", ""))
            if (
                not 0 < low <= high <= 100
                or principal <= 0
                or not AS_OF[:7] < start <= end
            ):
                raise ValueError("Invalid note terms")
            groups.append(
                {
                    "type": name.split()[0],
                    "principalMillions": principal,
                    "rates": [low, high],
                    "maturities": [start, end],
                }
            )
        break
    if [g["type"] for g in groups] != ["Automotive", "Energy"]:
        raise ValueError("Unexpected note coverage")
    return groups


def build(folder, online=False):
    refs = {}
    issuers = {}
    for key, (path, sha) in SOURCES.items():
        source = BASE + path
        file = folder / (sha + ".gz")
        payload = request(source) if online else gzip.decompress(file.read_bytes())
        if hashlib.sha256(payload).hexdigest() != sha:
            raise ValueError("Unreviewed filing content for " + key)
        if online:
            file.write_bytes(gzip.compress(payload, mtime=0))
        refs[key] = {"url": source, "sha256": sha}
        if key == "fund":
            issuers = fixed_bonds(payload)
        elif key == "TSLA":
            issuers[key] = {"groups": note_groups(payload)}
    if set(issuers) != set(ISSUERS):
        raise ValueError("Bond coverage differs from the published universe")
    return {"asOf": AS_OF, "sources": refs, "issuers": issuers}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--online", action="store_true", help="Download the four reviewed SEC filings"
    )
    args = parser.parse_args()
    folder = Path("data/public/bonds")
    folder.mkdir(parents=True, exist_ok=True)
    data = build(folder, args.online)
    output = Path("outputs/public/bonds.json")
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(json.dumps(data, separators=(",", ":"), allow_nan=False) + "\n")
    print(output)


if __name__ == "__main__":
    main()
