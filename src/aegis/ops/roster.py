"""Private, immutable membership vintages. An issuer can have several securities."""

import csv
import hashlib
import io
import json
import re
from collections import Counter, defaultdict
from datetime import UTC, date, datetime
from itertools import combinations

from ..providers import MEMBERSHIP
from .store import digest, encode

INDEXES = ("SP500", "DJIA")
EXTRA = {"name", "sector", "industry", "cik", "action", "action_date"}
IDENTIFIER = re.compile(r"[A-Za-z0-9][A-Za-z0-9_.:-]{0,79}")
TICKER = re.compile(r"[A-Z][A-Z0-9-]{0,9}")


def write(path, value):
    """Replace one complete checkpoint at a time under the coverage writer lock."""
    path.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
    tmp = path.with_suffix(".tmp")
    tmp.write_text(encode(value), encoding="utf8")
    tmp.replace(path)


def snapshot(root, key):
    if not re.fullmatch("[a-f0-9]{64}", key):
        raise ValueError("Use the exact roster snapshot ID")
    data = json.loads((root / "rosters" / f"{key}.json").read_bytes())
    if digest(data["payload"]) != key:
        raise ValueError("Roster checksum mismatch")
    return data


def exclude(row, reason):
    row.update(status="quarantined", reason=reason, public_eligible=False)


def parse(raw, as_of):
    """Use the same identity and interval fields as the local Membership adapter."""
    reader = csv.DictReader(
        io.StringIO(raw.decode("utf-8-sig"), newline=""), strict=True
    )
    header = reader.fieldnames or []
    required = set(MEMBERSHIP) | {"name", "sector", "industry", "cik"}
    if (
        len(header) != len(set(header))
        or not required <= set(header)
        or set(header) - required - EXTRA
    ):
        raise ValueError("Unexpected constituent columns. See OPERATIONS.md")
    rows = []
    groups = defaultdict(list)
    for line, values in enumerate(reader, 2):
        row = {k: (values.get(k) or "").strip() for k in set(header) | EXTRA}
        row.update(
            line=line,
            status="pending",
            reason=None,
            public_eligible=False,
            annual=[],
            quarterly=[],
            market={},
            last_success=None,
            missing=[],
        )
        rows.append(row)
        try:
            if None in values or None in values.values():
                raise ValueError("Malformed row")
            if row["index_id"] not in INDEXES:
                raise ValueError("Unknown index")
            if not all(
                IDENTIFIER.fullmatch(row[k]) for k in ("security", "issuer")
            ) or not TICKER.fullmatch(row["ticker"]):
                raise ValueError("Invalid security, issuer or SEC ticker")
            if (
                not row["name"]
                or not row["provider"]
                or not 0 < float(row["confidence"]) <= 1
            ):
                raise ValueError("Missing name, provider or valid confidence")
            if row["cik"]:
                if not re.fullmatch("[0-9]{1,10}", row["cik"]) or int(row["cik"]) == 0:
                    raise ValueError("Invalid CIK")
                row["cik"] = row["cik"].zfill(10)
            start = date.fromisoformat(row["effective"])
            end = date.fromisoformat(row["until"]) if row["until"] else date.max
            stamp = datetime.fromisoformat(row["available_at"])
            if not stamp.tzinfo or start >= end:
                raise ValueError("Invalid interval or missing knowledge timezone")
            if row["action"] or row["action_date"]:
                if not row["action"] or not row["action_date"]:
                    raise ValueError("Action and date must be paired")
                action = date.fromisoformat(row["action_date"])
                if row["action"].lower() in {"delisted", "merged"} and action != end:
                    raise ValueError("Terminal action must close the interval")
            if stamp.astimezone(UTC).date() > as_of:
                row.update(status="inactive", reason="not yet known")
                continue
            if not start <= as_of < end:
                row.update(status="inactive", reason="outside membership interval")
            for k in ("security", "ticker", "issuer"):
                groups[k, row[k]].append((start, end, row))
        except (ValueError, OverflowError) as exc:
            exclude(row, str(exc))
    if not rows:
        raise ValueError("Empty roster")
    for (field, _), entries in groups.items():
        for (a, b, left), (c, d, right) in combinations(entries, 2):
            overlap = a < d and c < b
            bad_cik = left["cik"] and right["cik"] and left["cik"] != right["cik"]
            conflict = (
                (field == "issuer" and bad_cik)
                or (
                    field == "ticker"
                    and overlap
                    and left["security"] != right["security"]
                )
                or (
                    field == "security"
                    and (
                        left["issuer"] != right["issuer"]
                        or (
                            overlap
                            and (
                                left["index_id"] == right["index_id"]
                                or left["ticker"] != right["ticker"]
                            )
                        )
                    )
                )
            )
            if conflict:
                for row in (left, right):
                    exclude(row, "Conflicting identity or overlapping membership")
    for row in rows:
        row["eligible"] = row["status"] == "pending"
    return rows


def membership(path, as_of, authorized):
    if not authorized:
        raise PermissionError("Authorized roster and private retention rights required")
    if as_of > datetime.now(UTC).date():
        raise ValueError("Future membership snapshot")
    raw = path.read_bytes()
    return {
        "as_of": as_of.isoformat(),
        "sha256": hashlib.sha256(raw).hexdigest(),
        "rows": parse(raw, as_of),
    }


def summary(rows):
    def counts(group):
        eligible = {r["security"] for r in group if r["eligible"]}
        good = [r for r in group if r["status"] == "validated"]
        return {
            "eligible_securities": len(eligible),
            "eligible_companies": len({r["issuer"] for r in group if r["eligible"]}),
            "public_snapshot_securities": len(
                {r["security"] for r in good if r["public_eligible"]}
            ),
            "excluded_rows": sum(
                r["status"] in ("excluded", "quarantined") for r in group
            ),
            "market_errors": dict(
                Counter(r["market_error"] for r in group if r.get("market_error"))
            ),
            "processed_securities": len({r["security"] for r in good}),
            "processed_companies": len({r["cik"] for r in good}),
            "with_market_data": len({r["security"] for r in good if r["market"]}),
            "inactive_rows": sum(r["status"] == "inactive" for r in group),
            "pending_rows": sum(r["status"] == "pending" for r in group),
            "quarantined_rows": sum(r["status"] == "quarantined" for r in group),
            "exclusions": dict(
                Counter(
                    r["reason"]
                    for r in group
                    if r["status"] in ("excluded", "quarantined")
                )
            ),
            "missing_by_security": dict(
                Counter(
                    field
                    for _, field in {
                        (r["security"], field) for r in group for field in r["missing"]
                    }
                )
            ),
        }

    return {
        "scope": "Supplied roster only. Index completeness unverified.",
        "union": counts(rows),
        "indexes": {
            k: counts([r for r in rows if r["index_id"] == k]) for k in INDEXES
        },
    }
