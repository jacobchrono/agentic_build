"""Offline historical statement analysis, pilot regression and recovery."""

import json
import shutil
from copy import deepcopy
from datetime import date
from hashlib import sha256

import duckdb
import pytest

from aegis.data_cli import run
from aegis.financial import ingest, inspect_capture, lineage
from aegis.paths import SNAPSHOT
from aegis.performance import performance
from aegis.performance_report import render

CUTOFF = "2026-12-18T12:00:00Z"
HASH = "eb8d85dd53f513633810d8fc2821778d813bd8164b71e34cfe1f70979a619689"


@pytest.fixture(scope="module")
def report():
    raw = SNAPSHOT.read_bytes()
    if sha256(raw).hexdigest() != HASH:
        pytest.skip("December 13 pilot vintage unavailable")
    with duckdb.connect() as db:
        ingest(db, raw)
        return inspect_capture(db, CUTOFF)


@pytest.mark.parametrize(
    "symbol,start,end,sales,profit,op,ocf,capex,growth",
    [
        (
            "MSFT",
            "2025-10-01",
            "2026-09-30",
            346445,
            142631,
            163191,
            195878,
            135921,
            -23.1488,
        ),
        (
            "AAPL",
            "2025-09-28",
            "2026-09-26",
            478834,
            132175,
            158063,
            145097,
            9041,
            37.75451,
        ),
        ("PFE", "2025-09-29", "2026-09-27", 63625, 4033, None, 14173, 2387, 13.58905),
    ],
)
def test_pilot(report, symbol, start, end, sales, profit, op, ocf, capex, growth):
    model = performance(report, symbol)
    assert model["vintage"] == HASH
    c = model["companies"][symbol]
    assert len(c["annual"]) == 6 and len(c["quarterly"]) == 20
    t = c["ttm"]
    assert (t["start"], t["end"]) == (start, end)
    source = report["companies"][symbol]["quarterly"]
    assert t["accessions"] == [r["id"] for r in source[-4:]]
    assert t["prior_accessions"] == [r["id"] for r in source[-8:-4]]
    for k, v in (
        ("sales", sales),
        ("profit", profit),
        ("ocf", ocf),
        ("capex", capex),
        ("fcf", ocf - capex),
    ):
        assert t["usd"][k] == v * 1e6 == sum(r[k] for r in source[-4:])
    assert t["usd"]["assets"] == source[-1]["assets"]
    assert t["ratios"]["net_margin_pct"] == round(profit / sales * 100, 5)
    assert t["ratios"]["fcf_margin_pct"] == round((ocf - capex) / sales * 100, 5)
    assert t["ratios"]["fcf_growth_pct"] == growth
    assert t["ratios"]["current_ratio_x"] == round(
        source[-1]["currentAssets"] / source[-1]["currentDebt"], 5
    )
    assert t["ratios"]["roa_pct"] == round(
        200 * profit * 1e6 / (source[-1]["assets"] + source[-5]["assets"]), 5
    )
    assert c["quarterly"][-1]["ratios"]["roa_pct"] is None
    if op is None:
        assert t["usd"]["op"] is None and t["ratios"]["operating_margin_pct"] is None
        assert t["unavailable"]["operating_margin_pct"] == "missing op"
        assert t["ratios"]["net_margin_change_pp"] == -9.31472
        assert c["annual"][0]["blocked"] == ["availability"]
        assert c["annual"][2]["ratios"]["sales_growth_pct"] is None
    else:
        assert t["usd"]["op"] == op * 1e6
        assert t["ratios"]["operating_margin_pct"] == round(100 * op / sales, 5)


def test_comparable_fiscal_periods(report):
    a = performance(report)["companies"]
    apple = a["AAPL"]["annual"]
    assert (
        date.fromisoformat(apple[2]["end"]) - date.fromisoformat(apple[2]["start"])
    ).days + 1 == 371
    assert apple[-1]["usd"] == a["AAPL"]["ttm"]["usd"]
    assert a["MSFT"]["annual"][-1]["end"] == "2026-06-30"
    assert a["MSFT"]["quarterly"][-1]["label"] == "Q1"
    assert a["PFE"]["quarterly"][-4]["ratios"]["cash_conversion_x"] is None


def test_extended_reconciliation_and_missing_quarters(report):
    issues = performance(report, issues=True)["companies"]
    assert len(issues) == 56
    residuals = {
        (s, r["year_end"], r["field"]): r["difference_usd"] / 1e6
        for s, c in issues.items()
        for r in c["fiscal_review"]
        if r["rule"] == "annual difference"
    }
    assert residuals == {
        ("JNJ", "2023-12-31", "sales"): -7863,
        ("JNJ", "2023-12-31", "gross"): -4405,
        ("T", "2022-12-31", "sales"): -8393,
        ("T", "2022-12-31", "op"): -104,
        ("MCD", "2024-12-31", "fcf"): 2,
        ("HON", "2024-12-31", "op"): 73,
        ("RTX", "2023-12-31", "op"): 70,
    }
    for s in ("TSLA", "AMD"):
        last = issues[s]["fiscal_review"][-1]
        assert (
            last["missing"] == ["Q4"]
            and last["annual_amended"]
            and last["amendment_ids"]
        )
    for s in ("TSLA", "AMD", "HON", "JPM"):
        c = performance(report, s)["companies"][s]
        assert c["withheld"] and "ttm" not in c
        assert "Withheld" in render(performance(report, s))
    assert issues["JPM"]["unknown_acceptance"]
    assert issues["MCD"]["trailing_holds"] == ["annual difference: fcf"]
    held = performance(report, "MCD")["companies"]["MCD"]["ttm"]
    assert held["blocked"] == ["annual difference: fcf"] and "usd" not in held
    assert "Held" in render(performance(report, "MCD"))


def test_missing_denominator_and_revenue_definition(report):
    altered = deepcopy(report)
    c = altered["companies"]["MSFT"]
    c["quarterly"][-1]["currentDebt"] = 0
    c["quarterly"][-1]["salesAlt"] = True
    result = performance(altered, "MSFT")["companies"]["MSFT"]
    assert result["ttm"]["blocked"] == ["mixed revenue definitions"]
    q = result["quarterly"][-1]
    assert q["ratios"]["sales_growth_pct"] is None
    assert q["unavailable"]["current_ratio_x"] == "nonpositive denominator"


def test_dates_and_html(report):
    with pytest.raises(ValueError, match="later than cutoff"):
        performance(report | {"cutoff": "2026-12-01T00:00:00Z"})
    data = performance(report | {"capture": "stale"})
    assert all(c["withheld"] and "annual" not in c for c in data["companies"].values())
    data = performance(report)
    data["companies"]["MSFT"]["company"]["name"] = "<script>unsafe</script>"
    page = render(data)
    assert "Operating income unavailable" in page
    assert "<script" not in page and "&lt;script&gt;" in page
    assert "47.10%" in page and "33.01%" in page and HASH in page


def test_offline_cli_and_restore(report, tmp_path, capsys):
    run(["analyze", "pfe", "--as-of", CUTOFF, "--json"])
    output = json.loads(capsys.readouterr().out)
    assert list(output["companies"]) == ["PFE"]
    run(["analyze", "--as-of", CUTOFF, "--html"])
    html = capsys.readouterr().out.strip()
    with pytest.raises(SystemExit):
        run(["issues", "--html"])
    path = tmp_path / "historical.duckdb"
    with duckdb.connect(str(path)) as db:
        ingest(db, SNAPSHOT.read_bytes())
    copy = shutil.copyfile(path, tmp_path / "restored.duckdb")
    assert path.read_bytes() == copy.read_bytes()
    with duckdb.connect(str(copy), read_only=True) as db:
        db.execute("set timezone='Asia/Tokyo'")
        restored = inspect_capture(db, "2026-12-18T05:00:00-07:00", HASH)
        assert performance(restored) == performance(report)
        assert render(performance(restored)) == html
        assert (
            lineage(db, restored, "PFE", "fcf")["observations"][0]["accepted"]
            .isoformat()
            .endswith("+00:00")
        )
        assert inspect_capture(db, "2026-12-21T00:00:00Z")["capture"] == "stale"
