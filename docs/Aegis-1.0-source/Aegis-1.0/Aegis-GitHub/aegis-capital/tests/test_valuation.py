"""Independent hand solutions in USD for the synthetic valuation case."""

import json
import sys
from copy import deepcopy
from datetime import timedelta
from pathlib import Path

import pandas as pd
import pytest

from aegis import cli
from aegis.ops.claims import matches, references
from aegis.ops.evidence import evidence_tools, packet, valuation
from aegis.valuation import Inputs, market_window, value
from aegis.valuation_cli import example


def amounts(rows):
    return {k: v["value"] for k, v in rows.items()}


def test_golden_statements_and_capital():
    p, cfg, frame = example()
    result = value(p, cfg, frame)
    rows = result["calculations"]
    # Four 100m quarters vs four 80m. Capital 400m -> 500m, NOPAT 64m.
    # E = 10m * 80, D = 200m. 80% * 11.5% + 20% * 5% * 80% = 10%.
    expected = {
        "ttm_sales": 400e6,
        "ttm_profit": 50e6,
        "ttm_op": 80e6,
        "ttm_capex": 25e6,
        "ttm_ocf": 100e6,
        "ttm_fcf": 75e6,
        "operating_margin": 0.2,
        "ttm_growth": 0.25,
        "sales_growth_2024-12-31": 0.25,
        "balance_assets": 800e6,
        "average_capital": 450e6,
        "roic": 0.1422222222222222,
        "current_ratio": 2,
        "debt_to_equity": 0.57142857142857,
        "debt_to_assets": 0.25,
        "market_cap": 800e6,
        "net_claims": 150e6,
        "enterprise_value": 950e6,
        "ev_sales": 2.375,
        "ev_ebit": 11.875,
        "pe": 16,
        "price_fcf": 10.6666666667,
        "peer_median": 8,
        "peer_implied_ev": 640e6,
        "beta": 1.5,
        "risk_free": 0.04,
        "cost_equity": 0.115,
        "cost_debt": 0.05,
        "wacc": 0.10,
    }
    for k, v in expected.items():
        assert rows[k]["value"] == pytest.approx(v), k
    for row in rows.values():
        assert all(
            row[k]
            for k in (
                "formula",
                "units",
                "inputs",
                "evidence",
                "calculated_at",
                "assumptions",
                "limitations",
            )
        )
        assert "missing" in row
        assert row["value"] is not None or row["missing"] or row["withheld"]
    assert rows["cost_debt"]["value"] != cfg.coupon
    assert value(p, cfg, frame) == result


def test_golden_terminal_values_and_bridge():
    p, cfg, frame = example()
    rows = amounts(value(p, cfg, frame)["calculations"])
    # In millions, level FCFF = 80 * .8 * .75 = 48. A level perpetuity costs 480.
    # Exit value is 8 * 80 = 640 at year two, a premium of 160/1.21 today.
    assert rows["dcf.base.year_1.reinvestment"] == 16e6
    assert rows["dcf.base.year_2.fcff"] == 48e6
    assert rows["dcf.base.growth.ev"] == pytest.approx(480e6)
    assert rows["dcf.base.growth.equity"] == pytest.approx(330e6)
    assert rows["dcf.base.growth.per_share"] == pytest.approx(33)
    assert rows["dcf.base.exit.terminal"] == 640e6
    assert rows["dcf.base.exit.per_share"] == pytest.approx(46.22314049586777)
    assert rows["dcf.base.sensitivity.0bp.0bp"] == pytest.approx(33)
    assert (
        rows["dcf.base.sensitivity.100bp.0bp"]
        < 33
        < rows["dcf.base.sensitivity.-100bp.0bp"]
    )
    assert rows["dcf.bear.growth.per_share"] < 33 < rows["dcf.bull.growth.per_share"]
    cfg = cfg.model_copy(
        update={
            "years": 7,
            "minority": 10e6,
            "other_assets": 5e6,
            "diluted_shares": 13e6,
        }
    )
    rows = amounts(value(p, cfg, frame)["calculations"])
    assert rows["dcf.base.year_7.fcff"] == 48e6
    assert rows["dcf.base.growth.per_share"] == pytest.approx(25)


def test_rate_guards_and_missing_inputs():
    p, cfg, frame = example()
    cfg = cfg.model_copy(update={"credit_spread": None})
    rows = value(p, cfg, frame)["calculations"]
    assert rows["cost_debt"]["missing"] == ["spread"]
    assert rows["wacc"]["value"] is None and rows["dcf.base.exit.ev"]["value"] is None
    cfg = cfg.model_copy(update={"risk_free": 0.03, "borrowing_yield": 0.07})
    assert value(p, cfg, frame)["calculations"]["wacc"]["value"] == pytest.approx(
        0.0952
    )
    scenarios = {
        k: v.model_copy(update={"terminal_growth": 0.0952})
        for k, v in cfg.scenarios.items()
    }
    rows = value(p, cfg.model_copy(update={"scenarios": scenarios}), frame)[
        "calculations"
    ]
    assert rows["dcf.base.growth.ev"]["value"] is None
    assert rows["dcf.base.exit.ev"]["value"] > 0
    with pytest.raises(ValueError):
        Inputs.model_validate({**cfg.model_dump(), "credit_spread": 0.05})
    with pytest.raises(ValueError):
        Inputs.model_validate({**cfg.model_dump(), "tax": 20})


def test_restrictions_and_leakage():
    p, cfg, frame = example()
    for fields in (
        {"sector": "Banking"},
        {"industry": "REIT"},
        {"sic": "4911"},
        {"experimental": True},
    ):
        result = value({**p, **fields}, cfg, frame)
        assert result["restriction"]
        assert all(
            result["calculations"][k]["value"] is None
            for k in ("wacc", "roic", "enterprise_value", "dcf.base.exit.per_share")
        )
    with pytest.raises(ValueError, match="future"):
        value(
            p, cfg.model_copy(update={"cutoff": cfg.cutoff - timedelta(days=1)}), frame
        )
    invalid = deepcopy(p)
    invalid["quarters"][-1]["accepted"] = "2025-04-01T00:00Z"
    with pytest.raises(ValueError, match="unavailable"):
        value(invalid, cfg, frame)
    with pytest.raises(ValueError, match="Total-return"):
        value(p, cfg, frame.assign(basis="split_adjusted"))
    frame.loc[frame.security == "SIMIDX", "adjusted"] = 100
    rows = value(p, cfg, frame)["calculations"]
    assert rows["beta"]["withheld"] == "Benchmark variance too small"
    assert rows["ttm_sales"]["value"] == 400e6


def test_authorized_market_versions_and_forecast_errors():
    p, cfg, frame = example()
    first = frame.iloc[[0]].copy()
    first["available_at"] = pd.Timestamp(cfg.cutoff) - pd.Timedelta(hours=1)
    first["high"] = first["close"] = first["adjusted"] = 120
    revised = pd.concat([frame, first])
    current, _, raw = market_window(revised, cfg)
    assert current.iloc[0] == 120 and raw.iloc[0] == frame.iloc[0].close
    first["available_at"] = pd.Timestamp(cfg.cutoff) + pd.Timedelta(days=1)
    result = value(p, cfg, pd.concat([frame, first]), evaluate=True)
    assert result["calculations"]["beta"]["value"] == pytest.approx(1.5)
    study = result["price_experiment"]
    assert set(study["mae"]) == {"ARIMA(1,1,0)", "AR(2)", "MA(1)", "last close"}
    for method, score in study["mae"].items():
        inputs = result["calculations"]["price_only." + method]["inputs"]
        folds = inputs["folds"]
        assert len(folds) == 6 and all(r["through"] < r["target"] for r in folds)
        assert score == pytest.approx(
            sum(abs(r[inputs["prediction"]] - r["actual"]) for r in folds) / 6
        )
    assert study["mae"]["last close"] == pytest.approx(1.56096607314)
    assert result["calculations"]["dcf.base.growth.per_share"][
        "value"
    ] == pytest.approx(33)


def test_agent_field_reconciliation():
    p = packet("AAPL")
    cfg = Inputs(
        symbol="AAPL",
        cutoff=pd.Timestamp(p["as_of"]).to_pydatetime(),
        evidence="snapshot",
    )
    rows = value(p, cfg)["calculations"]
    data = evidence_tools(p)["fundamentals"]
    refs = references("fundamentals", data)
    field = "fundamentals.ttm_capex_usd"
    assert refs[field]["value"] == rows["ttm_capex"]["value"]
    assert not matches({**refs[field], "value": 1}, refs)
    assert rows["enterprise_value"]["value"] is None
    assert not valuation(packet("JPM"))["available"]


def test_local_cli(tmp_path, monkeypatch, capsys):
    monkeypatch.chdir(tmp_path)
    p, cfg, market = example()
    market.to_parquet("market.parquet")
    monkeypatch.setattr("aegis.valuation_cli.packet", lambda symbol: p)
    Path("inputs.json").write_text(cfg.model_dump_json())
    args = [
        "aegis",
        "value",
        "SIM",
        "--inputs",
        "inputs.json",
        "--market",
        "market.parquet",
    ]
    monkeypatch.setattr(sys, "argv", args)
    with pytest.raises(SystemExit):
        cli.main()
    monkeypatch.setattr(sys, "argv", [*args, "--authorized"])
    cli.main()
    result = json.loads(Path(capsys.readouterr().out.strip()).read_text())
    assert result["calculations"]["wacc"]["value"] == pytest.approx(0.10)


def test_missing_benchmark_future_peers_and_market_time():
    p, cfg, frame = example()
    future = cfg.peers[0].model_copy(
        update={"available_at": cfg.cutoff + timedelta(seconds=1)}
    )
    rows = value(
        p, cfg.model_copy(update={"peers": [future]}), frame[frame.security == "SIM"]
    )["calculations"]
    assert rows["peer_median"]["value"] is None
    assert rows["peer.SIM-P"]["withheld"]
    assert rows["beta"]["missing"] == ["benchmark"]
    assert rows["market_cap"]["value"] == 800e6
    with pytest.raises(ValueError, match="pre-close"):
        value(p, cfg, frame.assign(available_at=frame.session + pd.Timedelta(hours=1)))
