"""An opt-in private SEC universe. Listing identity never establishes index membership."""

import csv
import gzip
import hashlib
import json
import re
from datetime import UTC, datetime
from pathlib import Path

from filelock import FileLock

from ..company import cover_shares, current_reports, trailing
from ..public_data import ACCESSION, extract, iso, periods, submissions
from ..public_sources import ISSUERS, MAX_BYTES, request
from .store import encode, private_path, state_directory

SELECTED = [
    "AVGO",
    "AMAT",
    "KLAC",
    "LRCX",
    "MDT",
    "GILD",
    "PANW",
    "ISRG",
    "NOW",
    "INTU",
    "V",
    "MA",
    "AXP",
    "MU",
    "ADP",
    "ADI",
    "ACN",
    "BKNG",
    "SYK",
    "UBER",
    "ABT",
    "DHR",
    "MRVL",
    "SNPS",
    "CDNS",
    "FTNT",
    "TMO",
    "ROST",
    "TJX",
]
LISTING = "https://www.sec.gov/files/company_tickers_exchange.json"


def symbols(path=None):
    if not path:
        return SELECTED
    with Path(path).open(encoding="utf-8-sig", newline="") as handle:
        reader = csv.DictReader(handle)
        if reader.fieldnames != ["symbol"]:
            raise ValueError("Expected one column called symbol")
        result = [row["symbol"] for row in reader]
    if (
        not 1 <= len(result) <= 600
        or len(set(result)) != len(result)
        or not all(re.fullmatch(r"[A-Z][A-Z0-9-]{0,9}", v) for v in result)
    ):
        raise ValueError("Invalid roster")
    return result


def mapping(symbol, listing):
    if listing["fields"] != ["cik", "name", "ticker", "exchange"]:
        raise ValueError("Listing schema changed")
    rows = [r for r in listing["data"] if r[2] == symbol]
    if len(rows) != 1 or rows[0][3] not in ("NYSE", "Nasdaq"):
        raise ValueError("No unique NYSE or Nasdaq listing")
    cik = str(rows[0][0]).zfill(10)
    if not re.fullmatch(r"[0-9]{10}", cik) or int(cik) == 0:
        raise ValueError("Invalid CIK")
    return cik


def urls(symbol, cik):
    return {
        symbol + "-sub": f"https://data.sec.gov/submissions/CIK{cik}.json",
        symbol + "-facts": f"https://data.sec.gov/api/xbrl/companyfacts/CIK{cik}.json",
    }


def read(root, key, url, online=False, *, verify_only=False):
    """Recheck the exact uncompressed source bytes on every local rebuild."""
    data = root / (key + ".json.gz")
    ref = root / (key + ".ref")
    if online:
        body = request(url)
        meta = {
            "url": url,
            "retrieved": datetime.now(UTC).isoformat(),
            "sha256": hashlib.sha256(body).hexdigest(),
        }
        parsed = json.loads(body)
        tmp = data.with_suffix(".part")
        tmp.write_bytes(gzip.compress(body, mtime=0))
        tmp.replace(data)
        tmp = ref.with_suffix(".tmp")
        tmp.write_text(encode(meta))
        tmp.replace(ref)
        return parsed, meta
    with gzip.open(data, "rb") as stream:
        body = stream.read(MAX_BYTES + 1)
    meta = json.loads(ref.read_bytes())
    if (
        meta["url"] != url
        or len(body) > MAX_BYTES
        or meta["sha256"] != hashlib.sha256(body).hexdigest()
    ):
        raise ValueError("Source integrity failure")
    return (None if verify_only else json.loads(body)), meta


def normalize(symbol, cik, sub, facts, cutoff):
    filings = submissions(symbol, sub, cutoff, cik=cik)
    if not filings:
        raise ValueError("Missing SEC submissions")
    frame, tags = extract(symbol, facts, filings, cutoff, cik=cik)
    annual, quarters = periods(frame, symbol, filings)
    latest = quarters[-1]
    if (
        latest["end"] < max(f["end"] for f in filings.values())
        or (cutoff.date() - iso(latest["end"])).days > 155
    ):
        raise ValueError("Latest financial period missing or stale")
    return {
        "symbol": symbol,
        "cik": cik,
        "sector": sub["sicDescription"],
        "tags": tags,
        "quarterly": quarters,
        "annual": annual,
        "lag": False,
        "ttm": trailing(quarters),
        "coverShares": cover_shares(facts["facts"], latest),
        "profile": {"reports": current_reports(sub, cutoff, ACCESSION)},
    }


def candidate(symbol, root, listing, listing_ref, online=False):
    cik = mapping(symbol, listing)
    refs = {"listing": listing_ref}
    values = {}
    for key, url in urls(symbol, cik).items():
        values[key], refs[key] = read(root, key, url, online)
    stamps = [datetime.fromisoformat(r["retrieved"]) for r in refs.values()]
    if any(s.tzinfo is None or s > datetime.now(UTC) for s in stamps):
        raise ValueError("Invalid capture timestamp")
    cutoff = min(stamps)
    issuer = normalize(
        symbol, cik, values[symbol + "-sub"], values[symbol + "-facts"], cutoff
    )
    return issuer, refs, cutoff.isoformat()


def directory():
    return private_path(state_directory() / "expanded")


def build(roster=None, online=False):
    requested = symbols(roster)
    root = directory()
    root.mkdir(exist_ok=True, parents=True, mode=0o700)
    result = {"available": {}, "excluded": {}}
    with FileLock(root / ".lock"):
        listing, meta = read(root, "listing", LISTING, online)
        for symbol in requested:
            if symbol in ISSUERS:
                continue
            try:
                issuer, refs, stamp = candidate(symbol, root, listing, meta, online)
                result["available"][symbol] = {
                    "cik": issuer["cik"],
                    "asOf": stamp,
                    "end": issuer["quarterly"][-1]["end"],
                    "sources": refs,
                    "ttm": bool(issuer["ttm"]),
                    "quarters": len(issuer["quarterly"]),
                }
            except (ValueError, FileNotFoundError, KeyError, gzip.BadGzipFile) as exc:
                result["excluded"][symbol] = str(exc)
        # Publish a local index only after a full pass. HTTP errors stop collection.
        tmp = root / "coverage.tmp"
        tmp.write_text(encode(result))
        tmp.replace(root / "coverage.json")
    return result


def available():
    from .onboarding import private_index

    index = directory() / "coverage.json"
    legacy = (
        set(json.loads(index.read_bytes())["available"]) if index.exists() else set()
    )
    index = private_index()
    return (legacy - set(index.get("blocked", []))) | set(index["symbols"])


def load(symbol):
    root = directory()
    with FileLock(root / ".lock"):
        if symbol not in available() or not re.fullmatch(
            r"[A-Z][A-Z0-9-]{0,9}", symbol
        ):
            raise ValueError("Unverified private candidate")
        from . import onboarding

        entry = onboarding.private_index()["symbols"].get(symbol)
        if entry:
            return onboarding.load(symbol, entry)
        record = json.loads((root / "coverage.json").read_bytes())["available"][symbol]
        issuer, refs, stamp = candidate(symbol, root, *read(root, "listing", LISTING))
        if refs != record["sources"] or issuer["cik"] != record["cik"]:
            raise ValueError("Capture changed. Rebuild coverage.")
        return issuer, refs, stamp
