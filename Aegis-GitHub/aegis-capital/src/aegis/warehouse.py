"""Content-addressed immutable batches. Caller holds writer lock."""

import gzip
import hashlib
import json
from pathlib import Path

import duckdb

from .providers import REGISTRY, check_prices

KEYS = {
    "dim_security": "security",
    "fact_index_membership": "security,index_id,effective,available_at",
    "fact_price_daily": "security,session,available_at",
    "fact_financial_normalized": "issuer,period,available_at",
    "fact_macro_observation": "series,observation,available_at",
}


FINNHUB_KEYS = {
    "finnhub_daily": "security,session",
    "finnhub_quote": "security,source_at",
    "finnhub_profile": "security,retrieved_at",
    "finnhub_metrics": "security,retrieved_at",
}


def digest(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def init(db):
    db.execute("SET TimeZone='UTC'")
    db.register("REGISTRY", REGISTRY)
    db.execute(
        "create table if not exists batches(snapshot varchar primary key, ingested_at timestamptz default now())"
    )
    db.execute("create or replace table source_registry as select * from REGISTRY")


def load(db: duckdb.DuckDBPyConnection, root: Path, frames: dict) -> str:
    return _store(db, root, frames, KEYS, demo=True)


def load_finnhub(db, root: Path, kind: str, frame) -> str:
    """Keep private batches separate from complete demo snapshots and marts."""
    name = f"finnhub_{kind}"
    return _store(db, root, {name: frame}, {name: FINNHUB_KEYS[name]})


def _store(db, root, frames, keys, *, demo=False):
    init(db)
    raw = json.dumps(
        {
            k: f.to_json(orient="table", date_unit="ns", double_precision=15)
            for k, f in frames.items()
        },
        sort_keys=True,
    ).encode()
    sid = digest(raw)
    bronze = root / "bronze" / (sid + ".json.gz")
    bronze.parent.mkdir(parents=True, exist_ok=True)
    if not bronze.exists():
        bronze.write_bytes(gzip.compress(raw, mtime=0))
    if digest(gzip.decompress(bronze.read_bytes())) != sid:
        raise ValueError("bronze checksum")
    if db.execute("select count(*) from batches where snapshot=?", [sid]).fetchone()[0]:
        return sid
    db.begin()
    try:
        if "finnhub_daily" in frames:
            check_prices(frames["finnhub_daily"])
        if demo:
            check_prices(frames["fact_price_daily"])
            facts = frames["fact_financial_normalized"]
            if (
                facts.isna().any().any()
                or (
                    (facts.assets - facts.liabilities - facts.equity).abs() > 0.001
                ).any()
            ):
                raise ValueError("balance sheet")
        silver = root / "silver" / sid
        silver.mkdir(parents=True, exist_ok=True)
        for name, key in keys.items():
            frame = frames[name]
            frame.to_parquet(silver / (name + ".parquet"), index=False)
            db.register("incoming", frame)
            db.execute(
                f"create table if not exists {name} as select *, '' as snapshot from incoming limit 0"
            )
            # Daily sessions and quote events are unique across incremental batches.
            index = f"snapshot,{key}" if demo else key
            db.execute(
                f"create unique index if not exists pk_{name} on {name}({index})"
            )
            db.execute(
                f"insert into {name} by name select *, ? as snapshot from incoming",
                [sid],
            )
        db.execute("insert into batches(snapshot) values (?)", [sid])
        db.commit()
    except Exception as error:
        db.rollback()
        (root / "quarantine").mkdir(exist_ok=True)
        (root / "quarantine" / sid).write_text(type(error).__name__)
        raise
    return sid


def marts(db, sid, settings):
    """Filter versions before ranking. The half-open membership interval excludes exits."""
    result = {}
    for name, key in KEYS.items():
        where = "snapshot=$sid"
        if name != "dim_security":
            where += " and available_at <= $cut"
            if name == "fact_index_membership":
                where += " and effective <= $cut"
            where += f" qualify row_number() over(partition by {key.rsplit(',', 1)[0]} order by available_at desc)=1"
        args = {"sid": sid}
        if "$cut" in where:
            args["cut"] = settings.cutoff
        result[name] = db.execute(
            f"select * exclude(snapshot) from {name} where {where}", args
        ).df()
    members = result["fact_index_membership"]
    members = members[members.until.isna() | (members.until > settings.cutoff)]
    ids = result["dim_security"]
    prices = result["fact_price_daily"]
    facts = result["fact_financial_normalized"]
    if (
        set(ids.security) != set(members.security)
        or set(ids.security) != set(prices.security)
        or set(ids.issuer) != set(facts.issuer)
        or ids.empty
    ):
        raise ValueError("incomplete demo coverage")
    if (
        settings.cutoff - prices.groupby("security").session.max()
    ).max().days > settings.stale_days:
        raise ValueError("stale")
    return (
        ids.sort_values("security"),
        prices.sort_values("session"),
        facts.sort_values(["issuer", "period"]),
        result["fact_macro_observation"],
    )
