"""Read-only inputs for private research. Never use embedded chart data."""

import hashlib
import json
from urllib.parse import urlencode
from urllib.request import HTTPRedirectHandler, build_opener

import numpy as np
import pandas as pd

from .network import require_network
from .public_sources import ISSUERS


class PriceError(ValueError):
    """A safe, user-facing reason for withholding a price or model."""


class _NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, *args, **kwargs):
        # The key is in the provider's query string. Never forward it.
        return None


def _unique(pairs):
    fields = dict(pairs)
    if len(fields) != len(pairs):
        raise PriceError("Duplicate price record")
    return fields


def parse_daily(symbol: str, body: bytes) -> pd.Series:
    """Decode the compact daily response. Keep raw closes separate from returns."""
    try:
        data = json.loads(body, object_pairs_hook=_unique)
        if not isinstance(data, dict) or "Time Series (Daily)" not in data:
            raise PriceError("No daily prices. Check API permissions and quota")
        meta = data["Meta Data"]
        if (
            symbol not in ISSUERS
            or meta["2. Symbol"] != symbol
            or meta["5. Time Zone"] not in ("US/Eastern", "America/New_York")
        ):
            raise PriceError("Unexpected security or timezone")
        records = data["Time Series (Daily)"]
        if not records or meta["3. Last Refreshed"][:10] != max(records):
            raise PriceError("Price date mismatch")
        closes = {}
        for day, quote in records.items():
            o, h, low, c, v = [
                float(quote[k])
                for k in ("1. open", "2. high", "3. low", "4. close", "5. volume")
            ]
            if (
                not np.isfinite([o, h, low, c, v]).all()
                or not 0 < low <= min(o, c) <= max(o, c) <= h
                or v <= 0
                or not v.is_integer()
            ):
                raise PriceError("Invalid OHLC or volume")
            closes[day] = c
        series = pd.Series(closes, name=symbol)
        series.index = pd.to_datetime(series.index, format="%Y-%m-%d")
        return series.sort_index()
    except PriceError:
        raise
    except (ValueError, OverflowError, TypeError, KeyError, AttributeError):
        raise PriceError("Invalid daily response") from None


def fetch_daily(symbol: str, key: str) -> tuple[pd.Series, str]:
    if symbol not in ISSUERS or not key or (key == "demo" and symbol != "IBM"):
        raise PriceError("Invalid ticker or missing API key")
    try:
        require_network()
    except PermissionError:
        raise PriceError("External price requests disabled offline") from None
    query = urlencode(
        {"function": "TIME_SERIES_DAILY", "symbol": symbol, "apikey": key}
    )
    try:
        with build_opener(_NoRedirect()).open(
            "https://www.alphavantage.co/query?" + query, timeout=20
        ) as response:
            body = response.read(500_001)
    except (OSError, ValueError):
        raise PriceError("Alpha Vantage request failed") from None
    if len(body) > 500_000:
        raise PriceError("Oversized response")
    return parse_daily(symbol, body), hashlib.sha256(body).hexdigest()


def csv_prices(body: bytes) -> dict[str, pd.Series]:
    """Authorized user file only. Reject mixing currencies, adjustments or listings."""
    from io import BytesIO

    try:
        frame = pd.read_csv(BytesIO(body), dtype=str, keep_default_na=False)
        if (
            list(frame) != ["symbol", "date", "close", "currency", "basis"]
            or frame.empty
            or not frame.symbol.isin(ISSUERS.keys()).all()
            or not frame.currency.eq("USD").all()
            or not frame.basis.eq("raw").all()
        ):
            raise PriceError("Expected known tickers and raw USD daily closes")
        frame["date"] = pd.to_datetime(frame.date, format="%Y-%m-%d")
        frame["close"] = pd.to_numeric(frame.close)
        if frame.duplicated(["symbol", "date"]).any():
            raise PriceError("Duplicate price record")
        return {
            s: g.set_index("date").close.sort_index().rename(s)
            for s, g in frame.groupby("symbol")
        }
    except PriceError:
        raise
    except (ValueError, TypeError, OverflowError):
        raise PriceError("Invalid CSV data") from None
