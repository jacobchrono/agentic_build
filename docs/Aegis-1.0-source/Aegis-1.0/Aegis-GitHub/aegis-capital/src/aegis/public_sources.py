"""Fixed public endpoints for the selected-issuer, data-only publication."""

import gzip
import hashlib
import json
import re
import time
from datetime import UTC, datetime
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.request import ProxyHandler, Request, build_opener

from filelock import FileLock

from .network import require_network
from .robots import RejectRedirect, check

ISSUERS = {
    "AAPL": ("0000320193", "Apple", "Consumer electronics"),
    "MSFT": ("0000789019", "Microsoft", "Software"),
    "JPM": ("0000019617", "JPMorgan Chase", "Banking"),
    "CVX": ("0000093410", "Chevron", "Energy"),
    "NVDA": ("0001045810", "NVIDIA", "Semiconductors"),
    "META": ("0001326801", "Meta Platforms", "Digital media"),
    "AMZN": ("0001018724", "Amazon", "Retail"),
    "KO": ("0000021344", "Coca-Cola", "Beverages"),
    "GOOGL": ("0001652044", "Alphabet", "Internet services"),
    "JNJ": ("0000200406", "Johnson & Johnson", "Health care"),
    "TSLA": ("0001318605", "Tesla", "Automotive"),
    "WMT": ("0000104169", "Walmart", "Retail"),
    "COST": ("0000909832", "Costco", "Retail"),
    "NFLX": ("0001065280", "Netflix", "Digital media"),
    "PEP": ("0000077476", "PepsiCo", "Beverages"),
    "HD": ("0000354950", "Home Depot", "Retail"),
    "AMD": ("0000002488", "Advanced Micro Devices", "Semiconductors"),
    "ORCL": ("0001341439", "Oracle", "Software"),
    "CRM": ("0001108524", "Salesforce", "Software"),
    "ADBE": ("0000796343", "Adobe", "Software"),
    "INTC": ("0000050863", "Intel", "Semiconductors"),
    "QCOM": ("0000804328", "Qualcomm", "Semiconductors"),
    "TXN": ("0000097476", "Texas Instruments", "Semiconductors"),
    "CSCO": ("0000858877", "Cisco Systems", "Networking"),
    "IBM": ("0000051143", "IBM", "Technology services"),
    "PG": ("0000080424", "Procter & Gamble", "Consumer products"),
    "MCD": ("0000063908", "McDonald's", "Restaurants"),
    "SBUX": ("0000829224", "Starbucks", "Restaurants"),
    "NKE": ("0000320187", "Nike", "Consumer products"),
    "LOW": ("0000060667", "Lowe's", "Retail"),
    "TGT": ("0000027419", "Target", "Retail"),
    "DIS": ("0001744489", "Walt Disney", "Entertainment"),
    "T": ("0000732717", "AT&T", "Telecommunications"),
    "VZ": ("0000732712", "Verizon", "Telecommunications"),
    "CMCSA": ("0001166691", "Comcast", "Telecommunications"),
    "PFE": ("0000078003", "Pfizer", "Health care"),
    "MRK": ("0000310158", "Merck", "Health care"),
    "LLY": ("0000059478", "Eli Lilly", "Health care"),
    "ABBV": ("0001551152", "AbbVie", "Health care"),
    "AMGN": ("0000318154", "Amgen", "Health care"),
    "CAT": ("0000018230", "Caterpillar", "Machinery"),
    "DE": ("0000315189", "Deere", "Machinery"),
    "HON": ("0000773840", "Honeywell", "Industrials"),
    "UNP": ("0000100885", "Union Pacific", "Transportation"),
    "UPS": ("0001090727", "UPS", "Transportation"),
    "F": ("0000037996", "Ford Motor", "Automotive"),
    "GM": ("0001467858", "General Motors", "Automotive"),
    "LMT": ("0000936468", "Lockheed Martin", "Aerospace"),
    "RTX": ("0000101829", "RTX", "Aerospace"),
    "BA": ("0000012927", "Boeing", "Aerospace"),
    "COP": ("0001163165", "ConocoPhillips", "Energy"),
    "EOG": ("0000821189", "EOG Resources", "Energy"),
    "SLB": ("0000087347", "SLB", "Energy"),
    "LIN": ("0001707925", "Linde", "Materials"),
    "APD": ("0000002969", "Air Products", "Materials"),
    "SHW": ("0000089800", "Sherwin-Williams", "Materials"),
}
CONTACT = "Aegis Capital Intelligence/1.0 (https://github.com/jacobchrono/agentic_build/issues)"
TREASURY = "https://home.treasury.gov/resource-center/data-chart-center/interest-rates/pages/xml?data=daily_treasury_yield_curve&field_tdr_date_value="
MAX_BYTES = 32 * 1024**2


def endpoints(year: int) -> dict[str, str]:
    urls = {"listing": "https://www.sec.gov/files/company_tickers_exchange.json"}
    for symbol, (cik, _, _) in ISSUERS.items():
        urls[symbol + "-sub"] = f"https://data.sec.gov/submissions/CIK{cik}.json"
        urls[symbol + "-facts"] = (
            f"https://data.sec.gov/api/xbrl/companyfacts/CIK{cik}.json"
        )
    for y in [year - 1, year]:
        urls[str(y)] = TREASURY + str(y)
    return urls


def request(url: str) -> bytes:
    """Only called with internal URLs. One writer, at most two requests per second."""
    require_network()
    archive = re.fullmatch(
        r"https://www[.]sec[.]gov/Archives/edgar/data/[0-9]+/[0-9]+/[A-Za-z0-9_.-]+",
        url,
    )
    official = (
        url == "https://www.sec.gov/files/company_tickers_exchange.json"
        or re.fullmatch(
            r"https://data[.]sec[.]gov/(submissions|api/xbrl/companyfacts)/CIK[0-9]{10}[.]json",
            url,
        )
        or re.fullmatch(re.escape(TREASURY) + r"[0-9]{4}", url)
    )
    if not (archive or official) or url.endswith(("/.", "/..")):
        raise PermissionError("Unregistered source path")
    check(url, CONTACT, official_api=bool(official))
    opener = build_opener(ProxyHandler({}), RejectRedirect())
    for attempt in range(3):
        time.sleep(0.55)
        try:
            with opener.open(
                Request(url, headers={"User-Agent": CONTACT}), timeout=40
            ) as response:
                if response.url != url:
                    raise ValueError("Unexpected redirect")
                body = response.read(MAX_BYTES + 1)
                if not body or len(body) > MAX_BYTES:
                    raise ValueError("Invalid payload size")
                return body
        except HTTPError as exc:
            # Abort on access denial or rate limit. Never retry before Retry-After.
            if (
                exc.code not in (500, 502, 503, 504)
                or exc.headers.get("Retry-After")
                or attempt == 2
            ):
                raise
        except (URLError, TimeoutError):
            if attempt == 2:
                raise
        time.sleep(2**attempt)
    raise RuntimeError("Retry limit")


def collect(root: Path) -> Path:
    root.mkdir(parents=True, exist_ok=True)
    with FileLock(str(root / "collect.lock"), timeout=0):
        sources = {}
        for name, url in endpoints(datetime.now(UTC).year).items():
            raw = request(url)
            sha = hashlib.sha256(raw).hexdigest()
            dest = root / (sha + ".gz")
            if not dest.exists():
                tmp = dest.with_suffix(".tmp")
                tmp.write_bytes(gzip.compress(raw, mtime=0))
                tmp.replace(dest)
            sources[name] = {
                "url": url,
                "sha256": sha,
                "retrieved": datetime.now(UTC).isoformat(),
            }
            print(name, len(raw), flush=True)
        dest = root / datetime.now(UTC).strftime("snapshot-%Y%m%dT%H%M%SZ.json")
        dest.write_text(json.dumps(sources, indent=2))
        return dest
