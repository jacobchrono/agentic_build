import duckdb
import pandas as pd
import pytest

from aegis.contracts import Settings
from aegis.providers import companyfacts, fixtures, load_local
from aegis.warehouse import load, marts

S = Settings(cutoff=pd.Timestamp("2025-03-31T23:59Z"))


def test_versions(tmp_path):
    f = fixtures()
    t = f["fact_financial_normalized"]
    f["fact_financial_normalized"] = pd.concat(
        [
            t,
            t.iloc[:1].assign(
                revenue=999, available_at=pd.Timestamp("2025-04-01", tz="UTC")
            ),
        ]
    )
    with duckdb.connect() as db:
        sid = load(db, tmp_path, f)
        assert load(db, tmp_path, f) == sid
        assert marts(db, sid, S)[2].iloc[0].revenue == 250
        with pytest.raises(ValueError, match="stale"):
            marts(db, sid, Settings(cutoff=pd.Timestamp("2025-05-01", tz="UTC")))


def test_quarantine(tmp_path):
    f = fixtures()
    f["fact_price_daily"].loc[0, "low"] = 999
    with duckdb.connect() as db, pytest.raises(ValueError):
        load(db, tmp_path, f)
    assert list((tmp_path / "quarantine").iterdir())


def test_sec():
    data = {
        "cik": 1,
        "facts": {
            "us-gaap": {"Revenue": {"units": {"USD": [{"accn": "a", "val": 1}]}}}
        },
    }
    assert companyfacts(data, {"a": "2025-01-01T12:00Z"}).iloc[0].unit == "USD"
    with pytest.raises(PermissionError):
        load_local(None, "Market")


def test_inputs(tmp_path):
    f = fixtures()
    for kind, table in [
        ("Market", "fact_price_daily"),
        ("Macro", "fact_macro_observation"),
    ]:
        df = (
            f[table]
            .rename(columns={"rate": "value"})
            .assign(unit="ratio", vintage="2025-03-10")
        )
        path = tmp_path / "feed.csv"
        df.to_csv(path, index=False)
        assert len(load_local(path, kind, authorized=True)) == len(df)
    m = f["fact_index_membership"].assign(
        issuer="one", ticker=["A", "B", "C", "D", "E"], provider="LAB", confidence=1
    )
    m.to_csv(path, index=False)
    assert load_local(path, "Membership", authorized=True).security.nunique() == 5
