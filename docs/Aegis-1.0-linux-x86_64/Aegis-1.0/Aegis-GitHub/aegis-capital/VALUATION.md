# Reproducible company valuation

Run from the repository root with Python 3.12 and Bash. All commands use local files. The example is entirely synthetic and runs without API credentials or model inference.

```bash
cd Aegis-GitHub/aegis-capital
uv sync --locked
RESULT=$(uv run --offline aegis value --example --evaluate)
python -m json.tool "$RESULT"
uv run --offline aegis value AAPL
uv run --offline pytest -q tests/test_valuation.py tests/test_math.py tests/test_forecast.py tests/test_committee.py
```

The CLI prints a content-addressed path under ignored `data/valuations/`. Keep these files private. The JSON carries the evidence packet, dated assumptions, market session dates, formulas, operands, units, evidence hashes, limitations and missing fields. The calculation date is the supplied analytical cutoff, held fixed for reproducibility. The packet contains accession IDs and source hashes. The market fingerprint covers the parsed input frame. Retain the original authorized inputs, Git revision and uv lockfile. Reuse requires an identical artifact digest.

## Synthetic results

The fictional SIM case uses a March 31, 2025 cutoff. The following amounts are in millions of USD unless stated otherwise. JSON amounts are unscaled USD.

| Calculation | Independent arithmetic | Result |
| --- | --- | ---: |
| Trailing sales growth | 400 / 320 − 1 | 25% |
| Operating margin | 80 / 400 | 20% |
| Reported free cash flow | 100 operating cash flow − 25 capex | 75 |
| ROIC | 64 NOPAT / average of 400 and 500 | 14.2222% |
| Current ratio | 180 / 90 | 2.00× |
| Enterprise value | 800 equity + 200 market debt − 50 cash | 950 |
| EV / trailing operating income | 950 / 80 | 11.875× |
| CAPM cost of equity | 4% + 1.5 × 5% | 11.5% |
| Marginal debt cost | 4% + 1% spread | 5% |
| WACC | 80% × 11.5% + 20% × 5% × (1 − 20%) | 10% |

The synthetic bond coupon is 3%. It describes contractual payments on an existing issue. Current borrowing cost requires a dated marginal yield or a current spread over the risk-free rate. A coupon alone leaves borrowing cost missing.

| Two-year case | Revenue growth | Operating margin | Terminal growth | Exit EV/EBIT | Perpetuity USD/share | Exit USD/share |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Bear | −2% | 16% | −1% | 6× | 18.90 | 21.95 |
| Base | 0% | 20% | 0% | 8× | 33.00 | 46.22 |
| Bull | 4% | 24% | 2% | 10× | 61.24 | 81.41 |

Base FCFF is 80 × 0.80 × 0.75 = 48 per year. A level perpetuity at 10% is worth 480. Subtracting 150 of net claims and dividing by 10 million diluted shares yields USD 33. The exit method capitalizes year-two EBIT at 8×, producing a terminal enterprise value of 640 in place of 480. The discounted difference is 160 / 1.10², or USD 13.22 per share. The two estimates are alternative terminal methods. No scenario probabilities are implied.

### Base sensitivity in USD per diluted share

| WACC | Growth −0.5% | Growth 0% | Growth +0.5% |
| --- | ---: | ---: | ---: |
| 9% | 35.76 | 38.33 | 41.21 |
| 10% | 30.92 | 33.00 | 35.30 |
| 11% | 26.93 | 28.64 | 30.51 |

## Issuer inputs

A statement-only call reads the existing frozen SEC and Treasury packet. The AAPL snapshot dated December 13, 2026 returned trailing sales of USD 478.834 billion, operating margin of 33.01% and free cash flow of USD 136.056 billion. It withheld WACC and enterprise value without market and capital inputs. These are snapshot calculations, with no live refresh.

Use the example's `assumptions` object to inspect the JSON schema. Replace every synthetic input with independently supported company data. Do not reuse the sample's yields, prices, peers or scenario estimates for a real issuer.

```bash
uv run --offline aegis value AAPL \
  --inputs /private/AAPL-inputs.json \
  --market /private/market.parquet --authorized --evaluate
```

- The [strict input contract](src/aegis/valuation.py) requires `symbol`, timezone-aware `cutoff` and an `evidence` reference to the dated assumption workpaper. Use the snapshot timestamp or later. Include sources, dates and security identifiers for the estimates. The operator is responsible for input provenance and economic comparability. The engine validates structure and calculations.
- Supply `tax`, `equity_premium`, `benchmark`, and optionally `risk_free` and `sessions` (default 252). Rates are annual fractions. With no override, the packet's ten-year Treasury yield is converted from percent and must be within seven days. Choose either `credit_spread` or `borrowing_yield`. Optional `coupon` is descriptive only.
- Provide `opening_book_debt` and `book_debt` at the beginning and end of the trailing year, plus `market_debt`, `preferred`, `preferred_cost` when applicable, `minority`, `other_assets` and `diluted_shares`. Enter known zeros explicitly. Use absolute dollars and share counts. Other assets exclude cash. All cash is treated as surplus. Review restricted cash, leases, dilution, minority interests and multi-class issuers before relying on this simplification.
- Optional `peers` contain symbol, matching sector, available_at, evidence, enterprise_value and ttm_ebit. Nonpositive denominators, nonpositive peer EV, mismatched sectors and peer data outside the preceding seven days are excluded. Inspect individual multiples alongside the peer median. A small sample has limited interpretive value.
- Supply `years` from 1 to 15 and `scenarios` with bear, base and bull entries. Each takes constant annual `growth`, `margin`, `reinvestment`, `terminal_growth` and `exit_ebit`. Reinvestment is net capex plus incremental operating working capital as a fraction of NOPAT. Each year uses end-year discounting. Terminal growth applies to final FCFF. Check whether that growth is sustainable at the chosen reinvestment rate. The exit multiple applies to final-year EBIT. The ledger shows discounted terminal contribution and suppresses an invalid perpetuity spread.
- Use an authorized Market CSV or Parquet with `security,session,available_at,open,high,low,close,adjusted,volume,currency,basis`. Use exact issuer and benchmark IDs, UTC session dates, actual UTC availability, raw USD closes and distribution-adjusted levels marked `total_return`. Split-only Finnhub candles do not meet this contract. Beta requires the full matching XNYS window plus one initial price. It estimates the slope of daily simple returns with an intercept. A constant or absent benchmark withholds beta and dependent calculations.

## Audit and boundaries

The existing company trailing function checks fiscal alignment across eight quarters. The valuation ledger adds operating income, capex and other available flows. Balance-sheet items are closing stocks. The SEC adapter's `currentDebt` is total current liabilities and `debt` is noncurrent long-term debt. Neither supplies total interest-bearing borrowings. ROIC uses operating income after normalized tax over average book invested capital. The equity bridge reverses the same nonoperating adjustments used in enterprise value. The share count for observed market capitalization is the filing cover count. Per-share DCF requires a separate diluted count.

The original five-year demo discounts an illustrative FCF proxy. The private committee's static cash-yield sensitivity uses an assumed hurdle. Neither establishes a company WACC. New committee packets expose Python-computed trailing operating income, margin and capex through the permissioned fundamentals tool. Model citations must reconcile to the supplied tool fields. The standalone valuation runs without an LLM and never passes arbitrary assumptions or unsupported DCF numbers to the committee.

The conservative sector screen withholds standard enterprise analysis for financial companies, real estate, regulated utilities, and unreviewed private coverage. These require separate sector review. Commercial banks may require residual-income analysis and REITs may need NAV or FFO. No substitutes are inferred. Stale fiscal data, missing inputs, unreconciled periods and inappropriate denominators cause a block, a null result or an explicit input error.

### Separate price experiment

With `--evaluate`, the [existing forecast engine](src/aegis/forecast.py) trains on expanding windows of 70 through 95 observations and tests six subsequent five-session endpoints. Raw closes are frozen by each session's UTC day-end. Later corrections are excluded from earlier fits. The naive forecast is the last training close. MAE is the mean absolute difference between each forecast and its realized endpoint. The synthetic run returned USD/share MAEs of 1.5461 for ARIMA(1,1,0), 1.5890 for AR(2), 1.5216 for MA(1) and 1.5610 for the naive baseline. Six synthetic errors provide no basis for claiming predictive superiority. Price forecasts never determine the fundamental scenarios.
