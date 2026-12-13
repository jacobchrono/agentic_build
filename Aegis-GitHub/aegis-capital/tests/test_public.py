import json
from datetime import UTC, datetime
from pathlib import Path

import pytest

from aegis.public_data import build, calculate, extract, iso, submissions, treasury
from aegis.public_sources import ISSUERS, endpoints


def test_public_snapshot():
    path = Path(__file__).resolve().parents[3] / "docs/snapshot.json"
    data = json.loads(path.read_text())
    assert set(data) == {"asOf", "sources", "issuers", "tenors", "rates"}
    assert set(ISSUERS) == {c["symbol"] for c in data["issuers"]}
    assert all(a[0] < b[0] for a, b in zip(data["rates"], data["rates"][1:]))
    for c in data["issuers"]:
        assert c["cik"] == ISSUERS[c["symbol"]][0]
        assert len(c["annual"]) >= 5 and len(c["quarterly"]) >= 12
        for row in c["annual"] + c["quarterly"]:
            assert row["end"] <= row["filed"] <= data["asOf"][:10]
            assert row["profitMargin"] == pytest.approx(
                100 * row["profit"] / row["sales"], abs=0.00001
            )
            if row.get("derived"):
                assert row["priorId"] and "eps" not in row["derived"]
            if "fcf" in row:
                assert row["fcf"] == row["ocf"] - row["capex"] and c["symbol"] != "JPM"
            if row.get("breaks"):
                assert "salesGrowth" not in row


def test_units_and_versions():
    fact = {
        "accn": "0000320193-25-000001",
        "filed": "2025-11-01",
        "form": "10-K",
        "fp": "FY",
        "start": "2024-10-01",
        "end": "2025-09-30",
        "val": 120,
    }
    payload = {
        "cik": 320193,
        "facts": {
            "us-gaap": {"NetIncomeLoss": {"units": {"USD": [fact], "EUR": [fact]}}}
        },
    }
    stamp = datetime(2025, 12, 1, tzinfo=UTC)
    filing = {
        fact["accn"]: {"end": fact["end"], "filed": fact["filed"], "form": "10-K"}
    }
    frame, _ = extract("AAPL", payload, filing, stamp)
    assert frame.amount.tolist() == [120]
    payload["facts"]["us-gaap"]["NetIncomeLoss"]["units"]["USD"].append(
        dict(fact, val=130)
    )
    with pytest.raises(ValueError, match="conflicting"):
        extract("AAPL", payload, filing, stamp)


def test_fail_closed(tmp_path):
    with pytest.raises(ValueError, match="mapping"):
        submissions("CVX", {"cik": "0000034088"}, datetime.now(UTC))
    with pytest.raises(ValueError):
        calculate({"sales": 1, "assets": 1, "ocf": 3, "capex": -1}, False)
    with pytest.raises(ValueError):
        treasury(
            b"<feed><properties><NEW_DATE>2030-01-01</NEW_DATE></properties></feed>",
            2030,
            iso("2025-01-01"),
        )
    manifest = tmp_path / "manifest.json"
    manifest.write_text(
        json.dumps(
            {
                k: {
                    "url": url,
                    "retrieved": "2025-01-01T00:00:00Z",
                    "sha256": "../invalid",
                }
                for k, url in endpoints(2025).items()
            }
        )
    )
    with pytest.raises(ValueError, match="Invalid source"):
        build(manifest)


def test_fiscal_quarters():
    import pandas as pd

    from aegis.public_data import periods

    rows = []
    # Synthetic five-year run. Annual sales 100, nine months 60, hence Q4 40.
    for year in range(2021, 2026):
        for i, end in enumerate(["03-31", "06-30", "09-30", "12-31"], start=1):
            fp = f"Q{i}" if i != 4 else "FY"
            base = [
                str(year * 10 + i),
                f"{year}-{end}",
                f"{year}-{end}",
                "10-K" if i == 4 else "10-Q",
                fp,
            ]
            for k, v in {"assets": 100, "liabilities": 40, "equity": 60}.items():
                rows.append([*base, "point", k, None, v])
            for k, v in {"sales": i * (i + 1) * 5, "profit": i * 2, "eps": i}.items():
                rows.append(
                    [*base, "quarter" if i == 1 else "ytd", k, f"{year}-01-01", v]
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
    )
    annual, quarter = periods(frame, "AAPL", {})
    assert len(annual) == 5
    assert quarter[-1]["sales"] == 40
    assert "eps" not in quarter[-1]
    assert quarter[-1]["profitMargin"] == 5
    assert quarter[-1]["salesGrowth"] == 0
    frame.loc[frame.metric == "assets", "amount"] = 10**8
    with pytest.raises(ValueError, match="balance mismatch"):
        periods(frame, "AAPL", {})
