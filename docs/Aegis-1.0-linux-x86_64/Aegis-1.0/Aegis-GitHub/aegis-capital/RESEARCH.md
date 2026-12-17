# Private research workflow

**Offline Stable 1.0** · Follow the [offline runbook](../../OFFLINE.md) for the packaged edition. External calls are disabled by default. Connected procedures below apply only to a separately authorized development environment. The offline launcher always enforces local operation.

Run these commands inside `Aegis-GitHub/aegis-capital` in a Git checkout with Python 3.12 and uv. The output is one self-contained HTML file per run under `outputs/research/<UTC timestamp>/index.html`. Choose a company from the menu. Companies with a price experiment appear first. Each report records its own evidence dates and input hashes. Use private storage for the report and any downloads.

## Getting started

```sh
uv sync --locked
uv run --offline aegis-research --offline
uv run aegis-research --demo-ibm
```

The first report needs only the checked-in SEC snapshot. The second explicitly retrieves the [Alpha Vantage daily IBM example](https://www.alphavantage.co/documentation/#daily). No credentials or subscription are needed for that example.

## Other companies

Obtain a [free Alpha Vantage key](https://www.alphavantage.co/support/#api-key) for permitted private use. Verify [terms](https://www.alphavantage.co/terms_of_service/) and your entitlements before use. The API key goes in the local environment or a secret manager. Never put it in chat, a public website, a committed file or a command argument. In Bash a hidden prompt can set it for this shell.

```bash
read -rsp 'Alpha Vantage key ' ALPHAVANTAGE_API_KEY
export ALPHAVANTAGE_API_KEY
uv run aegis-research --online AAPL,MSFT
unset ALPHAVANTAGE_API_KEY
```

For the full selection, use `uv run aegis-research --batch 1`, then batches 2 and 3 on separate quota days with the variable set. The alphabetical groups currently contain 20, 20 and 16 tickers. The provider lists 25 daily requests for most free datasets. Check remaining quota, including other applications. The local limit is 20 symbols per invocation with a 12-second pause between requests. The process stops fetching on provider rejection. A partial report identifies failures and exits nonzero. Each run is separate. Mixing stale forecasts from different sessions could give misleading comparisons.

Alternatively, use a permitted local file with `uv run --offline aegis-research --csv data/prices.csv`. A single file can cover all companies at the same cutoff. The required header in order is `symbol,date,close,currency,basis`. Supply one row per exchange date and ticker. Use ISO dates, positive daily closing prices, USD and the literal basis `raw`. Keep source attribution and retention records with the file. This command never reads browser chart data. A mixed basis, unrecognized symbol or duplicate key blocks the import.

## Reading the report

The operating review evaluates revenue growth, the change in net margin, the latest quarter and cash conversion. Its decision rules and the forecast methodology are in [METHODOLOGY.md](METHODOLOGY.md). Each review links to SEC evidence and provides a sector question and a check that could change the conclusion. Investigate changes in business mix, earnings quality and one-time items before relying on growth. This screen does not determine fair value or suitability. A valuation bridge, sector-appropriate comparables, corporate actions, downside scenarios, conflicts review and human approval are outstanding.

Forecasts are exploratory. The baseline extrapolates the last close. Six historical windows do not establish predictive power. The raw price model excludes dividends and does not adjust splits. The last finalized trading session can change after generation. Check both filing and price dates. The report has no public publish path and no order interface. Public display, redistribution, commercial data processing and paid services require separate rights or authorization.

Automated Google News search is disabled, including the former `--personal-reader` option. Retain existing records only where authorized. Local price experiments compare AR(2), MA(1), ARIMA and the last close.
