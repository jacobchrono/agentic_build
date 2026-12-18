"""Offline financial evidence. A capture is a complete version, never a delta."""

import itertools
import json
import math
import re
from datetime import UTC, datetime
from hashlib import sha256

import pandas as pd

from .company import trailing
from .public_data import ACCESSION, FLOWS, STOCKS, TENORS, iso, statement_tags
from .public_sources import ISSUERS, endpoints

VERSION = "snapshot-1"
CORE = (
    "sales",
    "profit",
    "assets",
    "cash",
    "liabilities",
    "debt",
    "op",
    "ocf",
    "capex",
    "fcf",
)
EXTRA = {"redeemable", "temporaryParent", "temporaryTotal"}
FIELDS = sorted(set(FLOWS) | set(STOCKS) | EXTRA | {"fcf"})
LIMITS = {"statement": 155, "capture": 7, "curve": 7, "bond": 92}
SCHEMA = """
create table if not exists captures (
 vintage varchar primary key, captured timestamptz unique not null,
 transform varchar not null, original blob not null, imported timestamptz default now());
create table if not exists evidence_sources (
 vintage varchar references captures, source_id varchar, url varchar not null,
 checksum varchar not null, retrieved timestamptz not null, primary key(vintage,source_id));
create table if not exists companies (
 vintage varchar references captures, cik varchar, company_name varchar not null,
 sector varchar, sic varchar, industry varchar, primary key(vintage,cik));
create table if not exists listings (
 vintage varchar, listing_id varchar, cik varchar, symbol varchar, exchange varchar,
 primary key(vintage,listing_id), unique(vintage,symbol),
 foreign key(vintage,cik) references companies);
create table if not exists periods (
 vintage varchar, cik varchar, period_end date, fiscal varchar, accession varchar,
 filed date, accepted timestamptz, metadata json, primary key(vintage,cik,period_end,fiscal),
 foreign key(vintage,cik) references companies);
create table if not exists facts (
 vintage varchar, cik varchar, period_end date, fiscal varchar, metric varchar,
 amount double not null, unit varchar, concept varchar, basis varchar, prior_id varchar,
 primary key(vintage,cik,period_end,fiscal,metric),
 foreign key(vintage,cik,period_end,fiscal) references periods);
create table if not exists exceptions (
 vintage varchar, cik varchar, period_end date, fiscal varchar, severity varchar,
 rule varchar, detail varchar,
 foreign key(vintage,cik,period_end,fiscal) references periods);
create table if not exists curves (
 vintage varchar references captures, observed date, tenor varchar, par_pct double,
 primary key(vintage,observed,tenor));
create view if not exists validated_facts as
 select f.*, p.accession,p.accepted,p.filed,c.captured,c.transform
 from facts f join periods p using(vintage,cik,period_end,fiscal)
 join captures c using(vintage)
 where p.accepted is not null and not exists (
 select 1 from exceptions e where (e.vintage,e.cik,e.period_end,e.fiscal)=
 (f.vintage,f.cik,f.period_end,f.fiscal) and e.severity='error');
"""


def stamp(value):
    dt = datetime.fromisoformat(value)
    if dt.utcoffset() is None:
        raise ValueError("timezone required")
    return dt.astimezone(UTC)


def fresh(day, as_of, category, limits=LIMITS):
    if not day:
        return "missing"
    age = (as_of - iso(day)).days
    if age < 0:
        return "future"
    return "within window" if age <= limits[category] else "stale"


def numeric(value):
    if (
        type(value) not in (int, float)
        or not math.isfinite(value)
        or abs(value) > 2**53
    ):
        raise ValueError("invalid amount")
    return value


def compare(a, b):
    return math.isclose(a, b, rel_tol=1e-12, abs_tol=1_000_000)


def problems(row, bank):
    """Period-level restrictions independent of the website's precomputed totals."""
    if row["amended"]:
        yield "error", "amendment", "review replacement filing"
    if row.get("breaks"):
        yield "error", "presentation", str(row["breaks"])
    if not row["accepted"]:
        yield "warning", "availability", "acceptance unknown"
    if row["sales"] <= 0 or row["assets"] <= 0:
        yield "error", "denominator", "nonpositive sales or assets"
    if "balanceTotal" in row and not compare(row["assets"], row["balanceTotal"]):
        yield "error", "balance total", "assets differ from reported total"
    equity = row.get("totalEquity", row.get("equity"))
    if equity is None or "liabilities" not in row:
        yield "warning", "components", "independent balance check unavailable"
    else:
        residual = (
            row["assets"]
            - row["liabilities"]
            - equity
            - sum(row.get(k, 0) for k in EXTRA)
        )
        if not compare(residual, 0):
            yield "error", "balance", str(residual)
    if row.get("capex", 0) < 0:
        yield "error", "capex", "negative outlay"
    if bank and "fcf" in row:
        yield "error", "bank", "industrial FCF unsupported"
    if "fcf" in row and (
        not {"ocf", "capex"} <= row.keys()
        or abs(row["fcf"] - (row["ocf"] - row["capex"])) > 0.01
    ):
        yield "error", "fcf", "check operating cash and capex"
    if (
        "profitMargin" in row
        and row["sales"] > 0
        and abs(numeric(row["profitMargin"]) - 100 * row["profit"] / row["sales"])
        > 1e-5
    ):
        yield "error", "margin", "profit / sales mismatch"


def review(company):
    """Return dated exceptions, including cross-period failures."""
    q = company["quarterly"]
    issues = []
    for rows in (q, company["annual"]):
        if not rows or any(a["end"] >= b["end"] for a, b in itertools.pairwise(rows)):
            raise ValueError("empty, duplicate or unordered history")
        for r in rows:
            for field in set(FIELDS) & r.keys():
                numeric(r[field])
            issues.extend(
                (r["end"], r["label"], *i)
                for i in problems(r, company["symbol"] == "JPM")
            )
    for i, r in enumerate(q):
        if r["label"] not in ("Q1", "Q2", "Q3", "Q4"):
            raise ValueError("invalid quarter")
        differences = set(r["derived"])
        if differences and (
            r["label"] == "Q1"
            or not differences <= (FLOWS.keys() - {"eps"}) & r.keys()
            or not ACCESSION.fullmatch(r.get("priorId") or "")
        ):
            raise ValueError("invalid derived field")
        if differences and not i:
            issues.append(
                (
                    r["end"],
                    r["label"],
                    "warning",
                    "lineage",
                    "prior filing outside window",
                )
            )
        if i:
            prev = q[i - 1]
            gap = (iso(r["end"]) - iso(prev["end"])).days
            if (
                not 80 <= gap <= 119
                or int(r["label"][1]) != int(prev["label"][1]) % 4 + 1
            ):
                issues.append((r["end"], r["label"], "error", "sequence", str(gap)))
            if r.get("derived") and (r.get("priorId") != prev["id"] or prev["amended"]):
                issues.append(
                    (
                        r["end"],
                        r["label"],
                        "error",
                        "quarterization",
                        "invalid predecessor",
                    )
                )
    for y in company["annual"]:
        if (
            y["label"] != "FY"
            or not 350 <= (iso(y["end"]) - iso(y["start"])).days + 1 <= 380
        ):
            raise ValueError("invalid fiscal year")
        parts = [r for r in q if y["start"] <= r["end"] <= y["end"]]
        if [r["label"] for r in parts] != ["Q1", "Q2", "Q3", "Q4"] or parts[-1][
            "end"
        ] != y["end"]:
            issues.append(
                (
                    y["end"],
                    "FY",
                    "warning",
                    "annual window",
                    "four aligned quarters unavailable",
                )
            )
            continue
        for k in ("sales", "profit", "ocf", "capex"):
            if k in y and all(k in r for r in parts):
                delta = y[k] - sum(r[k] for r in parts)
                if not compare(delta, 0):
                    for r in [y, *parts]:
                        issues.append(
                            (r["end"], r["label"], "error", "annual " + k, str(delta))
                        )
    return issues


def fact_rows(company, row):
    for k in FIELDS:
        if k not in row:
            continue
        tag = k
        if k == "sales" and row["salesAlt"]:
            tag = "salesAlt"
        if k == "profit" and row.get("commonIncome") and "profitAlt" in company["tags"]:
            tag = "profitAlt"
        derived = k in row.get("derived", [])
        concept = "ocf - capex" if k == "fcf" else company["tags"][tag]
        yield (
            k,
            row[k],
            "USD/share" if k == "eps" else "USD",
            concept,
            "calculated" if k == "fcf" else "difference" if derived else "snapshot",
            row.get("priorId") if derived else None,
        )


def migrate(db):
    db.execute("set timezone='UTC'")
    existing = {r[0] for r in db.execute("show tables").fetchall()}
    expected = {
        "captures",
        "companies",
        "listings",
        "evidence_sources",
        "periods",
        "facts",
        "curves",
        "exceptions",
        "validated_facts",
    }
    if existing and existing != expected:
        raise ValueError("use a separate empty database")
    db.execute(SCHEMA)
    if db.execute(
        "select count(*) from captures where transform<>?", [VERSION]
    ).fetchone()[0]:
        raise ValueError("unsupported transform")


def ingest(db, raw: bytes):
    """Import trusted Aegis statement extracts into a dedicated review store."""
    registered = False
    db.execute("begin")
    try:
        migrate(db)
        vintage = sha256(raw).hexdigest()
        if not db.execute(
            "select 1 from captures where vintage=?", [vintage]
        ).fetchone():
            data = json.loads(raw)
            capture = stamp(data["asOf"])
            if capture > datetime.now(UTC):
                raise ValueError("future capture")
            db.execute(
                "insert into captures values (?,?,?,?,default)",
                [vintage, capture, VERSION, raw],
            )
            batches = {
                k: []
                for k in (
                    "evidence_sources",
                    "companies",
                    "listings",
                    "periods",
                    "facts",
                    "exceptions",
                    "curves",
                )
            }
            allowed = endpoints(capture.year)
            sources = data["sources"]
            for name, src in sources.items():
                taken = stamp(src["retrieved"])
                if (
                    taken > capture
                    or allowed.get(name) != src["url"]
                    or not re.fullmatch("[0-9a-f]{64}", src["sha256"])
                ):
                    raise ValueError("unverified source")
                batches["evidence_sources"].append(
                    (name, src["url"], src["sha256"], taken)
                )
            if not data["issuers"] or "listing" not in sources:
                raise ValueError("missing identities")
            for c in data["issuers"]:
                sym, cik, ex = c["symbol"], c["cik"], c["exchange"]
                if (
                    sym not in ISSUERS
                    or ISSUERS[sym][0] != cik
                    or ex not in ("Nasdaq", "NYSE")
                ):
                    raise ValueError("unverified listing")
                if c["tags"] != statement_tags(sym):
                    raise ValueError("unreviewed concept mapping")
                collected = min(
                    stamp(sources[sym + s]["retrieved"]) for s in ("-sub", "-facts")
                )
                batches["companies"].append(
                    (
                        cik,
                        c["name"],
                        c["sector"],
                        c["profile"].get("sic"),
                        c["profile"].get("industry"),
                    )
                )
                batches["listings"].append((f"{cik}/{ex}/{sym}", cik, sym, ex))
                batches["exceptions"].extend((cik, *issue) for issue in review(c))
                for r in c["annual"] + c["quarterly"]:
                    key = (cik, r["end"], r["label"])
                    accepted = stamp(r["accepted"]) if r["accepted"] else None
                    if (
                        not ACCESSION.fullmatch(r["id"])
                        or not iso(r["end"]) <= iso(r["filed"]) <= collected.date()
                        or accepted
                        and not iso(r["end"]) <= accepted.date() <= collected.date()
                        or accepted
                        and accepted > collected
                        or r["form"]
                        != ("10-K" if r["label"] in ("FY", "Q4") else "10-Q")
                    ):
                        raise ValueError("invalid filing")
                    meta = {
                        k: v
                        for k, v in r.items()
                        if k not in FIELDS
                        and not k.endswith(("Growth", "Margin", "Ratio"))
                    }
                    batches["periods"].append(
                        (*key, r["id"], r["filed"], accepted, json.dumps(meta))
                    )
                    batches["facts"].extend((*key, *f) for f in fact_rows(c, r))
            if data["tenors"] != TENORS or not data["rates"]:
                raise ValueError("unexpected Treasury schema")
            for day, *values in data["rates"]:
                if iso(day) > stamp(sources[day[:4]]["retrieved"]).date():
                    raise ValueError("future observation")
                batches["curves"].extend(
                    (day, t, None if v is None else numeric(v))
                    for t, v in zip(TENORS, values, strict=True)
                )
            for table, rows in batches.items():
                if rows:
                    db.register("incoming", pd.DataFrame(rows))
                    registered = True
                    db.execute(
                        f"insert into {table} select ?,* from incoming", [vintage]
                    )
                    db.unregister("incoming")
                    registered = False
        db.execute("commit")
        return vintage
    except Exception:
        db.execute("rollback")
        if registered:
            db.unregister("incoming")
        raise


def select_capture(db, cutoff, vintage=None):
    """Never backdate a reconstructed observation to an earlier filing date."""
    result = db.execute(
        """select vintage,captured,original from captures
       where captured<=? and (? is null or vintage=?) order by captured desc limit 1""",
        [stamp(cutoff), vintage, vintage],
    ).fetchone()
    if not result:
        raise ValueError("no capture known at cutoff")
    sid, taken, raw = result
    if sha256(raw).hexdigest() != sid:
        raise ValueError("capture checksum mismatch")
    # A reopened read-only connection inherits the host timezone. Both the
    # age calculation and the receipt must use the original UTC calendar day.
    return sid, taken.astimezone(UTC), json.loads(raw)


def evidence_status(rows, ttm):
    return {
        "basis": "snapshot and calculated TTM",
        "unknown_acceptances": sum(not q.get("accepted") for q in rows),
        "amended_periods": sum(bool(q.get("amended")) for q in rows),
        "breaks": sum(bool(q.get("breaks")) for q in rows),
        "fcf_available": "fcf" in ttm,
        "investor_availability": "unverified",
    }


def inspect_capture(db, cutoff, vintage=None):
    """Return quality, coverage and verified trailing results for a single vintage."""
    sid, taken, data = select_capture(db, cutoff, vintage)
    today = stamp(cutoff).date()
    issues = {}
    for cik, end, label, level, rule, detail in db.execute(
        "select * exclude(vintage) from exceptions where vintage=? order by cik,period_end,fiscal,rule",
        [sid],
    ).fetchall():
        issues.setdefault(cik, []).append(
            {
                "end": str(end),
                "label": label,
                "level": level,
                "rule": rule,
                "detail": detail,
            }
        )
    rows = {}
    for cik, meta, amounts in db.execute(
        """
        select cik,metadata,json_group_object(metric,amount)
        from periods join facts using(vintage,cik,period_end,fiscal)
        where vintage=? group by cik,period_end,fiscal,metadata order by cik,period_end,fiscal
        """,
        [sid],
    ).fetchall():
        rows.setdefault(cik, []).append(json.loads(meta) | json.loads(amounts))
    results = {}
    for c in data["issuers"]:
        sym, cik = c["symbol"], c["cik"]
        annual = [r for r in rows[cik] if r["label"] == "FY"]
        q = [r for r in rows[cik] if r["label"] != "FY"]
        recent = q[-8:]
        errors = issues.get(cik, [])
        blocked = sorted(
            {
                e["rule"]
                for e in errors
                if e["label"] != "FY"
                and e["end"] >= recent[0]["end"]
                and (e["level"] == "error" or e["rule"] == "availability")
            }
        )
        t = {} if blocked else trailing(q, c["lag"])
        if not blocked and t != c["ttm"]:
            blocked.append("stored TTM mismatch")
        if not t and not blocked:
            blocked.append("no comparable trailing window")
        if len({r["id"] for r in recent}) != 8:
            blocked.append("filing count")
        if blocked:
            t = {}
        fields = (
            CORE if sym != "JPM" else ("sales", "profit", "assets", "interest", "fees")
        )
        missing = {k: sum(k not in r for r in q) for k in fields}
        last = q[-1]
        freshness = fresh(last["end"], today, "statement")
        summary = {
            "symbol": sym,
            "cik": cik,
            "name": c["name"],
            "sector": c["sector"],
            "sic": c["profile"].get("sic"),
            "industry": c["profile"].get("industry"),
            "exchange": c["exchange"],
            "listing_id": f"{cik}/{c['exchange']}/{sym}",
            "annual": len(annual),
            "first_fy": annual[0]["end"],
            "quarters": len(q),
            "first_quarter": q[0]["end"],
            "latest": last["end"],
            "filed": last["filed"],
            "accepted": last["accepted"],
            "accession": last["id"],
            "statement": freshness,
            "completeness_pct": round(
                100 * (1 - sum(missing.values()) / (len(q) * len(fields))), 2
            ),
            "missing_cells": sum(missing.values()),
            "expected_cells": len(q) * len(fields),
            "missing": missing,
            "errors": sum(e["level"] == "error" for e in errors),
            "warnings": sum(e["level"] == "warning" for e in errors),
            "ttm_ready": bool(t),
            "withheld": blocked,
            "price": "unavailable",
            "valuation": "withheld: no market inputs",
            "availability": "capture only",
            "ttm": t,
        }
        results[sym] = {
            "coverage": summary,
            "quality": errors,
            "filings": [
                f
                for f in c.get("filings", [])
                if f.get("accepted")
                and stamp(f["accepted"]) <= taken
                and iso(f["filed"]) <= taken.date()
                and ACCESSION.fullmatch(f["id"])
            ],
            "annual": annual,
            "quarterly": q,
            "sources": {
                k: data["sources"][k] for k in ("listing", sym + "-facts", sym + "-sub")
            },
        }
    return {
        "vintage": sid,
        "transform": VERSION,
        "captured": taken.isoformat(),
        "cutoff": stamp(cutoff).isoformat(),
        "capture": fresh(str(taken.date()), today, "capture"),
        "curve_date": max(r[0] for r in data["rates"]),
        "curve": fresh(max(r[0] for r in data["rates"]), today, "curve"),
        "companies": results,
    }


def lineage(db, report, symbol, metric):
    item = report["companies"][symbol]
    summary = item["coverage"]
    metric = {"revenue": "sales", "net_income": "profit"}.get(metric, metric)
    if metric not in FIELDS:
        raise ValueError("unknown statement field")
    keys = ["ocf", "capex", "fcf"] if metric == "fcf" else [metric]
    records = db.execute(
        """select period_end,fiscal,accession,accepted,metric,amount,
        unit,concept,basis,prior_id from facts join periods using(vintage,cik,period_end,fiscal)
        where vintage=? and cik=? and fiscal!='FY' and metric in (select unnest(?))
        order by period_end desc,metric""",
        [report["vintage"], summary["cik"], keys],
    )
    labels = [d[0] for d in records.description]
    return {
        "symbol": symbol,
        "metric": metric,
        "sources": item["sources"],
        "ttm": summary["ttm"].get(metric),
        "ttm_inputs": [r["id"] for r in item["quarterly"][-4:]]
        if metric in summary["ttm"]
        else [],
        "withheld": summary["withheld"],
        "observations": [
            dict(zip(labels, r)) | {"accepted": r[3].astimezone(UTC) if r[3] else None}
            for r in records.fetchall()
        ],
        "exceptions": item["quality"],
    }


def statement_inputs(report, symbol):
    """Adapter for valuation.statements. No price, forecast or permission to recommend."""
    summary = report["companies"][symbol]["coverage"]
    if (
        not summary["ttm_ready"]
        or summary["statement"] != "within window"
        or report["capture"] != "within window"
    ):
        raise ValueError("withheld: incomplete or stale evidence")
    return {
        "symbol": symbol,
        "as_of": report["captured"],
        "snapshot": report["vintage"],
        "ttm": summary["ttm"],
        "quarters": report["companies"][symbol]["quarterly"][-8:],
    }


def macro_as_of(frame, cutoff):
    """Authorized Macro panel from providers.load_local. Revisions are separate rows."""
    at = pd.Timestamp(stamp(cutoff))
    keys = ["series", "observation"]
    known = frame.loc[
        (frame.available_at <= at) & (frame.observation <= at) & (frame.vintage <= at)
    ]
    if (
        known.duplicated(keys + ["vintage", "available_at"]).any()
        or (known.groupby("series").unit.nunique() > 1).any()
    ):
        raise ValueError("ambiguous macro revision or unit")
    if not pd.to_numeric(known.value, errors="coerce").map(math.isfinite).all():
        raise ValueError("invalid macro value")
    return known.sort_values(["vintage", "available_at"]).drop_duplicates(
        keys, keep="last"
    )


def market_as_of(frame, security, start, cutoff):
    """One authorized US security. Preserve raw and adjusted columns, exclude unfinished sessions."""
    import exchange_calendars as xc

    from .providers import check_prices

    at = pd.Timestamp(stamp(cutoff))
    calendar = xc.get_calendar("XNYS")
    last = calendar.date_to_session(at.date(), direction="previous")
    if at < calendar.session_close(last) + pd.Timedelta(hours=1):
        last = calendar.previous_session(last)
    expected = calendar.sessions_in_range(start, last).tz_localize("UTC")
    if expected.empty:
        raise ValueError("empty session range")
    rows = frame.loc[
        (frame.security == security)
        & (frame.available_at <= at)
        & (frame.session >= expected[0])
        & (frame.session <= expected[-1])
    ].copy()
    check_prices(rows)
    rows = (
        rows.sort_values("available_at")
        .drop_duplicates("session", keep="last")
        .sort_values("session")
    )
    if rows.session.tolist() != expected.tolist():
        raise ValueError("missing or unexpected session")
    if any(
        row.available_at < calendar.session_close(row.session.date())
        for row in rows.itertuples()
    ):
        raise ValueError("price available before close")
    rows["review_action"] = rows.close.pct_change().abs() > 0.35
    return rows
