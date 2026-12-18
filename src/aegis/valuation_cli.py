"""Offline valuation entry point and deterministic synthetic example."""

import argparse
import json
from datetime import datetime
from pathlib import Path

import numpy as np
import pandas as pd

from .company import trailing
from .ops.evidence import packet
from .ops.store import digest, encode
from .providers import load_local
from .valuation import Inputs, value


def example():
    """Fictional USD cash flows and no-distribution prices, never a live fallback."""
    stamp = datetime.fromisoformat("2025-03-31T23:59:59+00:00")
    quarters = []
    for i, end in enumerate(pd.date_range("2023-03-31", periods=8, freq="QE")):
        filed = (end + pd.Timedelta(days=40)).date().isoformat()
        quarters.append(
            {
                "end": str(end.date()),
                "label": f"Q{i % 4 + 1}",
                "id": f"synthetic-{i}",
                "filed": filed,
                "accepted": filed + "T16:00:00Z",
                "sales": 80e6 if i < 4 else 100e6,
                "profit": 12.5e6,
                "op": 20e6,
                "ocf": 25e6,
                "capex": 6.25e6,
                "fcf": 18.75e6,
                "assets": 800e6,
                "equity": 350e6,
                "cash": 50e6,
                "currentAssets": 180e6,
                "currentDebt": 90e6,
            }
        )
    p = {
        "symbol": "SIM",
        "sector": "Synthetic",
        "as_of": stamp.isoformat(),
        "quarters": quarters,
        "ttm": trailing(quarters),
        "shares": {"value": 10e6, "date": "2025-01-15", "id": "synthetic-7"},
        "yield_date": "2025-03-31",
        "ten_year": 4.0,
        "sources": {"synthetic": "Illustrative inputs only"},
    }
    cfg = Inputs(
        symbol="SIM",
        cutoff=stamp,
        evidence="Synthetic capital and forecast assumptions",
        benchmark="SIMIDX",
        sessions=99,
        tax=0.20,
        equity_premium=0.05,
        credit_spread=0.01,
        coupon=0.03,
        book_debt=200e6,
        opening_book_debt=100e6,
        market_debt=200e6,
        preferred=0,
        minority=0,
        other_assets=0,
        diluted_shares=10e6,
        years=2,
        scenarios={
            name: {
                "growth": g,
                "margin": m,
                "reinvestment": 0.25,
                "terminal_growth": tg,
                "exit_ebit": multiple,
            }
            for name, g, m, tg, multiple in (
                ("bear", -0.02, 0.16, -0.01, 6),
                ("base", 0.0, 0.20, 0.0, 8),
                ("bull", 0.04, 0.24, 0.02, 10),
            )
        },
        peers=[
            {
                "symbol": "SIM-P",
                "sector": "Synthetic",
                "available_at": stamp,
                "evidence": "Synthetic peer",
                "enterprise_value": 600e6,
                "ttm_ebit": 75e6,
            }
        ],
    )
    import exchange_calendars as xc

    sessions = (
        xc.get_calendar("XNYS").sessions_window("2025-03-31", -100).tz_localize("UTC")
    )
    returns = np.random.default_rng(32).normal(0, 0.007, len(sessions) - 1)
    frames = []
    for symbol, beta, last in (("SIM", 1.5, 80), ("SIMIDX", 1, 100)):
        series = np.cumprod(np.r_[1, 1 + beta * returns])
        prices = series / series[-1] * last
        frames.append(
            pd.DataFrame(
                {
                    "security": symbol,
                    "session": sessions,
                    "available_at": sessions + pd.Timedelta(hours=22),
                    "open": prices,
                    "high": prices,
                    "low": prices,
                    "close": prices,
                    "adjusted": prices,
                    "volume": 1000,
                    "currency": "USD",
                    "basis": "total_return",
                }
            )
        )
    return p, cfg, pd.concat(frames, ignore_index=True)


def main(argv):
    parser = argparse.ArgumentParser(
        prog="aegis value",
        description="Offline USD valuation in private data/valuations",
    )
    target = parser.add_mutually_exclusive_group(required=True)
    target.add_argument("symbol", nargs="?", type=str.upper)
    target.add_argument("--example", action="store_true")
    parser.add_argument("--inputs", type=Path, help="Dated JSON assumptions")
    parser.add_argument(
        "--market", type=Path, help="Local Market file with total_return basis"
    )
    parser.add_argument(
        "--authorized",
        action="store_true",
        help="Confirm private local use and retention rights",
    )
    parser.add_argument(
        "--evaluate", action="store_true", help="Separate raw-price experiment"
    )
    args = parser.parse_args(argv)
    if args.example and (args.inputs or args.market):
        parser.error("Example inputs are fixed")
    root = Path.cwd() / "data" / "valuations"
    if (
        "docs" in {part.lower() for part in root.resolve().parts}
        or root.is_symlink()
        or root.parent.is_symlink()
    ):
        parser.error("Use a private project working directory")
    try:
        if args.example:
            p, cfg, market = example()
        else:
            p = packet(args.symbol)
            cfg = (
                Inputs.model_validate_json(args.inputs.read_bytes())
                if args.inputs
                else Inputs(
                    symbol=args.symbol,
                    cutoff=datetime.fromisoformat(p["as_of"]),
                    evidence="Frozen statement snapshot only",
                )
            )
            market = (
                load_local(args.market, "Market", authorized=args.authorized)
                if args.market
                else None
            )
        result = value(p, cfg, market, evaluate=args.evaluate)
        root.mkdir(parents=True, exist_ok=True, mode=0o700)
        path = root / f"{cfg.symbol}-{digest(result)}.json"
        if path.exists():
            if digest(json.loads(path.read_bytes())) != digest(result):
                raise ValueError("Valuation artifact altered")
        else:
            tmp = path.with_suffix(".tmp")
            tmp.write_text(encode(result), encoding="utf8")
            tmp.replace(path)
        print(path)
    except (OSError, ValueError, KeyError, StopIteration) as exc:
        parser.error(str(exc) or "No verified issuer")
