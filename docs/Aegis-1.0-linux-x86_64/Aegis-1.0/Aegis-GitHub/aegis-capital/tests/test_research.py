import json
import sys
from pathlib import Path

import pandas as pd
import pytest

from aegis.research import generate, main, review

SNAPSHOT = Path(__file__).resolve().parents[3] / "docs/snapshot.json"


def test_private_reviews_no_prices():
    data = json.loads(SNAPSHOT.read_bytes())
    data["issuers"][0]["name"] = "<script>invalid()</script>"
    page, count, errors = generate(
        [], None, None, pd.Timestamp("2026-12-13T21:00Z"), json.dumps(data).encode()
    )
    assert count == 0 and errors == {}
    assert page.count("<article ") == len(data["issuers"])
    assert page.count("Price forecast withheld") == len(data["issuers"])
    assert "<script>invalid()" not in page and "&lt;script&gt;" in page
    assert "corporate actions" in page
    assert not any(
        word in SNAPSHOT.read_text()
        for word in ["forecast", "apiKey", "baselineMae", "ALPHAVANTAGE_API_KEY"]
    )


def test_analyst_rule_order():
    c = {
        "symbol": "XYZ",
        "sector": "Retail",
        "quarterly": [{"salesGrowth": -3}],
        "ttm": {},
        "lag": False,
    }
    assert review(c)["label"] == "Reconcile filings"
    t = c["ttm"]
    t.update({"salesGrowth": 10, "marginChange": 2, "profit": -1})
    assert review(c)["label"] == "Loss review"
    t.update({"profit": 2, "fcf": 1})
    assert review(c)["label"] == "Growth and margin expansion"
    assert "50.0%" in review(c)["watch"]
    t["marginChange"] = 0
    assert review(c)["label"] == "Growth without margin expansion"
    c["lag"] = True
    assert review(c)["label"] == "Reconcile filings"


def test_csv_end_to_end(tmp_path):
    from test_forecast import CUTOFF, synthetic

    path = tmp_path / "prices.csv"
    series = synthetic()
    pd.DataFrame(
        {
            "symbol": "IBM",
            "date": series.index,
            "close": series.values,
            "currency": "USD",
            "basis": "raw",
        }
    ).to_csv(path, index=False)
    page, count, errors = generate([], None, path, CUTOFF, SNAPSHOT.read_bytes())
    assert count == 1 and errors == {}
    assert "Local CSV" in page and "2025-12-29" in page
    assert "Five-session mean absolute error" in page
    assert (
        page.count("Price forecast withheld")
        == len(json.loads(SNAPSHOT.read_text())["issuers"]) - 1
    )


def test_online_requires_environment_key(monkeypatch, capsys):
    monkeypatch.delenv("ALPHAVANTAGE_API_KEY", raising=False)
    monkeypatch.setattr(sys, "argv", ["aegis-research", "--online", "AAPL"])
    with pytest.raises(SystemExit):
        main()
    assert "ALPHAVANTAGE_API_KEY is missing" in capsys.readouterr().err


def test_batches_cover_every_company_once():
    from aegis.research import BATCH_SIZE, ISSUERS, batch_symbols

    batches = [batch_symbols(i) for i in range(1, (len(ISSUERS) - 1) // BATCH_SIZE + 2)]
    assert all(0 < len(batch) <= 20 for batch in batches)
    assert [symbol for batch in batches for symbol in batch] == sorted(ISSUERS)
