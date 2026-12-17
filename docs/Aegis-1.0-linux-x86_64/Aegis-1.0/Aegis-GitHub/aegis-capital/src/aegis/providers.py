"""Offline source contracts. No network transport or implicit usage rights."""

from pathlib import Path

import numpy as np
import pandas as pd

MEMBERSHIP = [
    "security",
    "issuer",
    "ticker",
    "index_id",
    "effective",
    "until",
    "available_at",
    "provider",
    "confidence",
]

REGISTRY = pd.concat(
    [
        pd.DataFrame(
            [
                ("SYNTHETIC", "ACI", "all demo fields", "internal draft"),
                ("Market", "operator", "daily OHLCV", "authorized files"),
                ("Macro", "operator", "vintage observations", "authorized files"),
                ("Membership", "operator", "dated constituents", "authorized files"),
            ],
            columns=["source", "owner", "capability", "rights"],
        ),
        pd.read_csv(
            Path(__file__).with_name("source_policy.csv"),
            dtype=str,
            keep_default_na=False,
        ),
    ],
    ignore_index=True,
).fillna("local only")


def load_local(path: Path, kind: str, *, authorized: bool = False) -> pd.DataFrame:
    if not authorized:
        raise PermissionError("Internal use rights required")
    required = (
        MEMBERSHIP
        if kind == "Membership"
        else {
            "Market": "security session available_at open high low close adjusted volume currency",
            "Macro": "series observation vintage available_at value unit",
        }[kind].split()
    )
    frame = (
        pd.read_parquet(path)
        if path.suffix == ".parquet"
        else pd.read_csv(path, dtype=str)
    )
    if not set(required) <= set(frame) or frame.empty:
        raise ValueError("schema")
    for col in set(required) & {
        "effective",
        "session",
        "observation",
        "vintage",
        "until",
        "available_at",
    }:
        frame[col] = pd.to_datetime(frame[col], utc=True)
    if frame[required].drop(columns=["until"], errors="ignore").isna().any().any():
        raise ValueError("unmapped")
    if kind == "Market":
        for col in ["open", "high", "low", "close", "adjusted", "volume"]:
            frame[col] = pd.to_numeric(frame[col])
        check_prices(frame)
    if kind == "Membership" and (
        frame.duplicated(["security", "index_id", "effective", "available_at"]).any()
        or (frame.until <= frame.effective).any()
        or frame.groupby("security").issuer.nunique().max() > 1
    ):
        raise ValueError("ambiguous membership")
    return frame


def companyfacts(payload: dict, accepted: dict) -> pd.DataFrame:
    """Retain raw unit/context. Filing dates alone cannot establish acceptance time."""
    rows = []
    for taxonomy, tags in payload["facts"].items():
        for tag, concept in tags.items():
            for unit, items in concept["units"].items():
                for item in items:
                    stamp = pd.Timestamp(accepted[item["accn"]])
                    if stamp.tz is None:
                        raise ValueError("timezone")
                    rows.append(
                        dict(
                            item,
                            cik=str(payload["cik"]).zfill(10),
                            taxonomy=taxonomy,
                            tag=tag,
                            unit=unit,
                            available_at=stamp.tz_convert("UTC"),
                        )
                    )
    return pd.DataFrame(rows)


def check_prices(p: pd.DataFrame):
    cols = ["low", "open", "close", "high", "adjusted", "volume"]
    if (
        not np.isfinite(p[cols]).all().all()
        or (p[cols[:-1]] <= 0).any().any()
        or (p.volume < 0).any()
        or (p.low > p[["open", "close"]].min(axis=1)).any()
        or (p.high < p[["open", "close"]].max(axis=1)).any()
        or (p.currency != "USD").any()
        or p.duplicated(["security", "session", "available_at"]).any()
    ):
        raise ValueError("price conflict")


def fixtures() -> dict[str, pd.DataFrame]:
    """Five fictional sectors, eight calendar quarters, simulated weekday sessions."""
    identities = []
    memberships = []
    prices = []
    statements = []
    for i, sector in enumerate(
        ["Software", "Energy", "Consumer", "Industrial", "Hardware"]
    ):
        security = f"SIM{i + 1}"
        issuer = f"DEMO{i + 1}"
        identities.append((security, issuer, sector))
        memberships.append((security, "LAB", "2023-01-01", None, "2023-01-01"))
        for q, end in enumerate(pd.date_range("2023-03-31", periods=8, freq="QE")):
            sales = 250 + 30 * i + q * (9 - i)
            statements.append(
                (
                    issuer,
                    end,
                    end + pd.Timedelta(days=45),
                    sales,
                    sales * (0.11 + 0.012 * i),
                    sales * 0.18,
                    sales * (0.04 + 0.01 * i),
                    1000,
                    400,
                    600,
                    120 + i * 30,
                    60,
                    20,
                )
            )
        for j, d in enumerate(pd.bdate_range("2024-01-01", "2025-03-31")):
            v = 45 + i * 8 + j * (0.03 + i * 0.004) + 3 * np.sin(j / (9 + i))
            prices.append(
                (
                    security,
                    d,
                    d + pd.Timedelta(hours=22),
                    v,
                    v + 1,
                    v - 1,
                    v,
                    v,
                    100000 + i * 5000,
                    "USD",
                )
            )

    def frame(rows, columns):
        f = pd.DataFrame(rows, columns=columns.split())
        for col in set(f) & {
            "effective",
            "until",
            "session",
            "period",
            "available_at",
            "observation",
        }:
            f[col] = pd.to_datetime(f[col], utc=True)
        return f

    return {
        "dim_security": frame(identities, "security issuer sector"),
        "fact_index_membership": frame(
            memberships, "security index_id effective until available_at"
        ),
        "fact_price_daily": frame(
            prices,
            "security session available_at open high low close adjusted volume currency",
        ),
        "fact_financial_normalized": frame(
            statements,
            "issuer period available_at revenue profit ocf capex assets liabilities equity debt cash shares",
        ),
        "fact_macro_observation": frame(
            [("LAB_RATE", "2025-02-28", "2025-03-10", 0.042)],
            "series observation available_at rate",
        ),
    }
