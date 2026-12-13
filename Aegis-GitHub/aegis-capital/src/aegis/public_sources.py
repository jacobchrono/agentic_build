"""Fixed public endpoints for the selected-issuer, data-only publication."""

import gzip
import hashlib
import json
import time
from datetime import UTC, datetime
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

from filelock import FileLock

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
    for attempt in range(3):
        time.sleep(0.55)
        try:
            with urlopen(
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
