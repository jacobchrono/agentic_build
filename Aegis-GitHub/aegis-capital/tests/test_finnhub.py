import pytest

from aegis.finnhub import FinnhubError, candle_rows, quote_rows


def test_quote():
    assert quote_rows({"t": 1700000000, "c": 10, "o": 9, "h": 11,
                       "l": 8, "pc": 9}) == [(1700000000, 9, 11, 8, 10, None, 9)]


def test_candles():
    data = {"s": "ok", "t": [1700000000], "o": [9], "h": [11],
            "l": [8], "c": [10], "v": [100]}
    assert candle_rows(data) == [(1700000000, 9, 11, 8, 10, 100, None)]
    assert candle_rows({"s": "no_data"}) == []
    data["v"] = []
    with pytest.raises(FinnhubError):
        candle_rows(data)


def test_bad_quote():
    with pytest.raises(FinnhubError):
        quote_rows({"t": 0, "c": 10, "o": 9, "h": 11, "l": 8, "pc": 9})
