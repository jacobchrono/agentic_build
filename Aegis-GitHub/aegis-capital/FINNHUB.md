# Finnhub private market-data collector

Run from Aegis-GitHub/aegis-capital after installing the locked dependencies. Set FINNHUB_API_KEY in a trusted runtime environment, never a committed file, URL, command argument or public website. Confirm your Finnhub subscription permits the intended use, retention and processing before running. Personal-use rights do not imply institutional use or redistribution.

Start with one quote:

```powershell
uv run python -m aegis.finnhub --symbols AAPL --confirm-private-use
```

Collect quotes for the entire currently verified SEC research universe:

```powershell
uv run python -m aegis.finnhub --all-covered --confirm-private-use
```

If entitled to the historical candle endpoint:

```powershell
uv run python -m aegis.finnhub --mode candle --symbols AAPL --days 365 --confirm-private-use
```

The collector defaults to 30 requests per minute and stops on provider errors, including authorization and rate-limit failures. Run one collector at a time, account for other applications sharing the key, and use a lower limit if required. Each successfully processed symbol is committed independently to private data/finnhub.sqlite (or AEGIS_STATE/finnhub.sqlite). Repeat runs preserve changed observations and deduplicate identical responses. Quotes and daily split-adjusted candles have separate basis labels. No quote is treated as a finalized session close. No live prices, credentials or raw responses are published to Pages.

This is a capture-only first step. The existing raw-close research and agent pipelines are not yet wired to this collector. Before enabling valuation and forecasts, verify provider entitlements, ticker mapping, currency, adjustment semantics, timestamps, exchange sessions and point-in-time lineage. Add incremental refresh/checkpointing and source capture retention where permitted. Do not substitute adjusted candles into raw-close contracts. Live API integration has not been verified.

Official documentation: https://finnhub.io/docs/api
