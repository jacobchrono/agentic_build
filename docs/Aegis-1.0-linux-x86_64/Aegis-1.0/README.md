# Aegis Capital Intelligence

**Offline Stable 1.0** · [Install, start, verify and restore locally](OFFLINE.md). Use the private launcher for the offline edition. The public links below and the connected development procedures require separate access.

A public dashboard of financial statements, company bonds and Treasury yields, with a separate [private Agent Operations Center](Aegis-GitHub/aegis-capital/OPERATIONS.md) and offline synthetic demo.

**[Open the dashboard](https://jacobchrono.github.io/agentic_build/)** · [Methods and sources](https://jacobchrono.github.io/agentic_build/#sources) · [Python project](Aegis-GitHub/aegis-capital/)

The static dashboard in `docs/` covers 56 selected issuers across 22 industries. It includes company websites, business locations, SEC industry codes, recent Form 8-K disclosures, quarterly and annual statements, trailing 12-month financials, CSV exports and a [Treasury yield bar chart](https://jacobchrono.github.io/agentic_build/#treasury) comparing two dates by maturity. Select a ticker on Overview, then choose Financials to see the associated filings.

The Company bonds panel shows up to six bonds in order of maturity. Select **View all** or **Details** for the full sample. The [sample](docs/bonds.json) comes from the September 30, 2026 holdings of Vanguard Total Bond Market Index Fund. It covers 1,083 fixed-rate USD bonds for 55 companies, including named subsidiary issuers for Linde and SLB. Other issues may be outstanding. The charts show contractual coupons, which can differ from current market yields. Tesla’s panel shows unpaid principal and rate and maturity ranges for the two groups of asset-backed notes in its 10-Q.

Each company has a price link and an optional [TradingView chart](https://www.tradingview.com/widget-docs/widgets/charts/symbol-overview/). Opening the chart contacts TradingView and may use third-party storage. Prices may be delayed or unavailable. Chart data stays with the provider, outside the snapshot, downloads and models. If the widget is blocked, use the direct ticker price link. Pages has no account, API key, price database, ratings, forecast outputs or trading integration.

## Private agent research

The [operator guide](Aegis-GitHub/aegis-capital/OPERATIONS.md) covers the FastAPI console, Docker, asynchronous workers, scheduling, API limits and the isolated local-model option. The CIO and eleven specialist roles use the OpenAI Agents SDK, typed handoffs and Python financial tools. Inspect actual execution history, vetoes, token receipts and evidence in the private Operations Center. A new installation starts empty. Private reports require human review and have no publication or trading integration.

[Architecture](Aegis-GitHub/aegis-capital/ARCHITECTURE.md) · [Validation and live-run limitations](Aegis-GitHub/aegis-capital/STATUS.md) · [Security](Aegis-GitHub/aegis-capital/SECURITY.md) · [Development plan](Aegis-GitHub/aegis-capital/PLAN.md)

## Private company reviews, firm news and forecasting

The optional company news panel loads third-party content on request. The private reader and price experiments stay outside Pages. Daily research compares ARIMA(1,1,0), AR(2) and MA(1) against an unchanged-close benchmark.

[Setup, input requirements and model limitations](Aegis-GitHub/aegis-capital/RESEARCH.md) · Run `uv run aegis-research --offline` for all company reviews from the Python directory. Use `uv run aegis-research --demo-ibm` to include the provider's online example. No plugin or account is needed for that example. Other tickers require an authorized API key or CSV. Generated HTML stays in gitignored outputs. Keep it out of Pages.

## Local preview and tests

From the repository root, run `python -m http.server 8000 --directory docs --bind 127.0.0.1` and visit http://127.0.0.1:8000. Python 3.12 and uv are required for the pipeline.

```sh
cd Aegis-GitHub/aegis-capital
uv sync --locked
uv run --offline pytest -q
uv run ruff check .
uv run aegis public-snapshot --dry-run
```

## Refresh and deploy

1. From the Python project directory, run `uv run aegis public-snapshot --online`. This makes sequential, read-only requests to SEC and Treasury with a declared project contact. Forks should set their own working project contact in public_sources.py. Source payloads and Parquet files remain in gitignored data/public. The candidate is outputs/public/snapshot.json. A failed request, conflicting fact or failed balance check stops replacement.
2. Review changes in issuer identity, filing dates, principal metrics and breaks. Inspect source hashes, reconcile any exceptions and check the dates against the linked filings. To rebuild from captured bytes, run `uv run aegis public-snapshot --manifest data/public/snapshot-YYYYMMDDTHHMMSSZ.json` using the actual manifest filename.
3. After review, copy only the candidate JSON to ../../docs/snapshot.json. Run tests again, preview the site, then commit it to main. No automatic data-fetch schedule runs. GitHub Pages should use **Deploy from a branch → main → /docs**. The source branch publishes independently of CI. Revert the release commit to roll back. Never copy raw files, credentials, internal analysis, or outputs into docs.
4. Verify the public URL, snapshot date, issuer selection, CSV and source links after deployment.

## Methodology

[SEC Company Facts and Submissions](https://www.sec.gov/search-filings/edgar-application-programming-interfaces) provide consolidated USD observations. [SEC reuse guidance](https://www.sec.gov/about/webmaster-frequently-asked-questions#reuse) covers public EDGAR filings. [Treasury XML](https://home.treasury.gov/treasury-daily-interest-rate-xml-feed) supplies par yields in percent. The data is retrieved separately from the offline demo. The public view has no claim to be a complete restatement history or a historical trading dataset.

The export matches original 10-Q and 10-K accessions to report ends, acceptance timestamps when available and US GAAP tags. Older accessions outside recent submissions use the most recent fiscal end in that filing and the filing date only. Instant balances use the period end. Duration filters distinguish discrete quarters and cumulative periods. Within-year differences apply to additive flows only. Q4 subtracts Q3 YTD from FY. Amended periods are flagged when amendment metadata is present. Annual versus quarter residuals above USD 1 million are marked and growth comparisons suppressed. The accounting test compares assets with liabilities plus equity including noncontrolling interests, or reported liabilities-and-equity totals where standalone liabilities are absent.

Revenue tags vary by issuer and date, as recorded in tags and salesAlt. JPM uses net revenue after interest expense and omits generic FCF. Free cash flow equals operating cash flow less positive asset purchases. The annual and quarterly CSVs use USD, ratios, per-share dollars and percentages, with missing values blank. This is a factual research aid only.

### Expanded issuer coverage

The December 13, 2026 snapshot covers six fiscal years and 20 quarters per issuer. Industry labels are editorial groupings. The comparison table supports combined industry and company search. Source dates and the verified SEC accession for each period are included. DUK, NEE, PLD and SO were excluded from this expansion because Company Facts stopped at March while newer September filings were available. XOM remains outside the list pending successor mapping.

Costco and PepsiCo use 12-week interim periods with a 16- or 17-week fourth quarter. For issuers with temporary equity, balance checks include reported redeemable interests and the parent portion separately, or the aggregate temporary equity amount, without double counting. CAT and F use reported income available to common shareholders. TGT uses that measure for older periods only. The export marks those periods with commonIncome and omits income growth across the change. Some companies report purchases of productive assets instead of the narrower PP&E measure. See the dashboard Sources tab for this list. Missing capex is never treated as zero.
