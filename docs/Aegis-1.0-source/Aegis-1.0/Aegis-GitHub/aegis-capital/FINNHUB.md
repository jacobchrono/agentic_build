# Private Finnhub market data

**Offline Stable 1.0** · Follow the [offline runbook](../../OFFLINE.md) for the packaged edition. External calls are disabled by default. Connected procedures below apply only to a separately authorized development environment. The offline launcher always enforces local operation.

Use Python 3.12 and Bash. Start at the repository root. Confirm that the account permits the requested exchange, private use, retention and any commercial use. No subscription is purchased or detected by this command. No provider data may be published to Git or Pages.

```bash
cd Aegis-GitHub/aegis-capital
uv sync --locked
uv run --offline aegis finnhub IBM AAPL --data quote profile metrics daily --dry-run
```

Dry runs need no credential. They read an existing catalog if present and show pending windows as Unix seconds without writing or contacting Finnhub. Supply space-separated tickers from the existing [ISSUERS mapping](src/aegis/public_sources.py). The default dataset is quote. Each run requires either `--dry-run` or `--online`. The uv flag `--offline` controls package resolution only.

For approved live use, inject `FINNHUB_API_KEY` through the process environment. If a secrets manager has not already set it, use this hidden Bash prompt with shell tracing disabled.

```bash
set +x
read -rs -p 'Finnhub API key: ' FINNHUB_API_KEY
printf '\n'
export FINNHUB_API_KEY
uv run --offline aegis finnhub IBM --online
uv run --offline aegis finnhub IBM AAPL --data quote profile metrics --online
```

Only with existing paid candle entitlement and explicit approval, seed a small history and then refresh it. Both calls skip previously stored sessions.

```bash
uv run --offline aegis finnhub IBM --data daily --since 2026-01-02 --authorize-candles --online
uv run --offline aegis finnhub IBM --data daily --authorize-candles --online
```

Clear the variable after use with `unset FINNHUB_API_KEY`. Never put credentials in command arguments, files, logs or tickets. The client uses the HTTPS `X-Finnhub-Token` header, disables redirects and environment proxies, and suppresses external error bodies.

## Endpoint and license limits

The [API reference](https://finnhub.io/docs/api) and [pricing](https://finnhub.io/pricing) describe product access. Verify current terms before use. An endpoint without a premium label can still be restricted by plan, region or license.

| Selection | Finnhub endpoint | Access and stored fields |
| --- | --- | --- |
| quote | [GET /quote](https://finnhub.io/docs/api/quote) | US quotes without a premium label. Price, open, high, low, previous close and quote time. International real-time prices require enterprise access and are excluded. |
| profile | [GET /stock/profile2](https://finnhub.io/docs/api/company-profile2) | Free profile variant. Name, exchange, USD market cap and outstanding shares in provider units of millions. |
| metrics | [GET /stock/metric](https://finnhub.io/docs/api/company-basic-financials) | No premium label. Only 52-week high and low are retained. |
| daily | [GET /stock/candle](https://finnhub.io/docs/api/stock-candles) | Premium. Daily OHLCV only. Both online authorization flags are mandatory. |
| Excluded | /stock/profile, /stock/split, /stock/dividend, /stock/financials | Premium endpoints. SEC filings remain authoritative for reported statements. |

## Storage and quality

- Run from the private project directory. The existing writer lock protects `data/catalog.duckdb`. Tables are `finnhub_quote`, `finnhub_profile`, `finnhub_metrics` and `finnhub_daily`. Content-addressed bronze batches contain normalized records only. Silver Parquet files live under `data/silver/<snapshot>/`. Protect the ignored data directory and backups. There is no public export.
- Rows include security, mapped CIK, provider, endpoint, currency, UTC source and retrieval timestamps, availability and quality. Availability starts at retrieval to avoid look-ahead. Profiles and metrics lack an observation timestamp, so `source_at` stays null and quality is `source_time_unknown`. Their freshness cannot be verified independently. Quotes and candles may omit ticker echoes. Mapping relies on the requested US symbol and rejects conflicting echoes.
- Quote cache lifetime is five minutes. Profile and metric lifetimes are 24 hours. Duplicate quote events are skipped. During trading, quotes over an hour old fail. Outside trading, freshness is measured against the last finalized session's closing hour.
- Daily refresh uses XNYS sessions through one hour after close, excluding holidays and weekends. Without `--since`, it starts at the first stored session or 30 calendar days before the latest finalized session on first use. Only gaps are fetched, in windows of up to 100 sessions. Calendar bounds apply. Invalid, incomplete, duplicated or stale windows fail without interpolation or synthetic substitution.
- Daily Parquet follows the Market contract. Both close and adjusted represent Finnhub's split-adjusted close. Never treat this as raw or dividend-adjusted. Incremental capture does not restate old history after splits or corrections. Reconcile corporate actions before cross-period analysis. No automatic connection to forecasts, demo marts or trading.
- Requests start at least 1.1 seconds apart per client. A transport failure, 429 or 5xx permits one retry after two seconds or a longer numeric Retry-After up to 30 seconds. Longer or unrecognized waits stop the run. Check shared account quota separately. Authentication, entitlement and exhausted retries stop the batch. Invalid observations fail the affected dataset. Prior committed windows remain available. Exit code 1 reports failure and 2 indicates CLI misuse. Resolve the cause and repeat the same command to resume.

Run offline checks with `uv run --offline pytest -q tests/test_finnhub.py tests/test_data.py`.
