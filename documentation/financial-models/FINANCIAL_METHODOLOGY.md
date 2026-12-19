# Reading financial outputs

For fictional companies see [lab assumptions](../DEMO.md#model-notes). Its simplified five-year FCFF projections and bond shocks are teaching examples. Never combine them with reported observations.

## Historical performance

From the checkout root after [installation](../getting-started/INSTALLATION.md), use the [review warehouse](../data/FINANCIAL_WAREHOUSE.md). Both commands read local evidence and write to the terminal. No account, provider call, private home, worker or inference is required. The example cutoff reproduces the December 13, 2026 capture as reviewed on December 18.

```powershell
$cutoff = '2026-12-18T12:00:00Z'
.\aegis.ps1 data analyze --as-of $cutoff
.\aegis.ps1 data analyze MSFT --as-of $cutoff --json
.\aegis.ps1 data issues
.\aegis.ps1 data issues TSLA --as-of $cutoff
```

Analyze defaults to MSFT, AAPL and PFE. Issues defaults to all covered companies. Supply a ticker to inspect one issuer. JSON is indented by default and `--json` makes it compact. Without a cutoff both commands use now. A historical cutoff cannot precede collection or be in the future. Do not use a past cutoff to imply a current result.

To save a standalone report, use a trusted, owner-only folder outside the checkout and public site. This example uses an existing private home from the [manual](../operations/OPERATING_MANUAL.md). Only the last command writes a file. Keep the report private.

```powershell
$privateRoot = if ($env:AEGIS_HOME) { $env:AEGIS_HOME } else { Join-Path $HOME '.aegis-offline' }
$dest = Join-Path $privateRoot ("performance-" + [guid]::NewGuid() + ".html")
$html = .\aegis.ps1 data analyze --as-of $cutoff --html
if ($LASTEXITCODE -or !$html) { throw 'No report produced' }
$html | Out-File -LiteralPath $dest -NoClobber -Encoding utf8
```

Open the local HTML file and select a company. The first table compares the trailing year with its four quarters. Expand annual and quarterly sections for the full history. Inspect the filing IDs, derived fields, prior accessions, retrieval dates and hashes before using a value. The evidence is a single historical extract. It cannot establish what was public before capture or support an earlier trading decision.

### Inputs, formulas and exclusions

[The model](../../src/aegis/performance.py) consumes `performance(inspect_capture(db, cutoff), symbol)` in Python. Pass `issues=True` for diagnostics. Use an isolated database following the warehouse guide. The top level pins the extract hash, UTC capture and cutoff, transformation and model versions. Under each symbol, `annual`, `quarterly` and `ttm` hold source accessions, comparison accessions, available dates, absolute USD, ratios, missing fields and withholding reasons. Quarter start dates are unknown where omitted. The trailing start is inferred as the day after the preceding comparable quarter end. HTML displays millions in the statements and billions in the summary.

| Measure | Calculation |
| --- | --- |
| Revenue, gross profit, operating income, profit, operating cash flow, capital spending and FCF | Use issuer-specific mapped flows in the extract. Verify FCF against operating cash less positive capital spending. Add only complete, eligible sets of four quarters. Preserve the mapped profit definition, including common income where flagged. |
| Cash, assets, current assets, current liabilities, liabilities, noncurrent long-term debt and parent equity | Use the closing balance. The legacy field currentDebt means current liabilities. Debt excludes current obligations. |
| Gross, operating, net, operating cash and free cash margins | Divide each flow by revenue and multiply by 100. Use totals before division. |
| Capital spending intensity and liabilities ratio | Spending divided by sales, or liabilities divided by assets, times 100. |
| Cash conversion and current ratio | Operating cash divided by profit, or current assets divided by current liabilities. Both are multiples. |
| Return on assets and asset turnover | Annual or trailing profit divided by average opening and closing assets times 100, or sales over the same average as a multiple. Exclude individual quarters. |
| Revenue and FCF growth, net margin change | Growth is 100 times the current divided by prior value less one, with the subtraction inside the parentheses. Subtract prior net margin from current in percentage points. Match prior fiscal labels 350–380 days apart, or use the preceding four quarters. No calendar-year substitution or week-count normalization. |

Inputs remain unrounded through the calculation. Ratios use five decimal places in JSON and two in HTML. Missing inputs or nonpositive denominators withhold the affected ratio. Negative earnings and negative FCF remain visible. A revenue concept change blocks sales growth and net margin comparison. A changed profit basis blocks the margin comparison. Missing operating income leaves cash flow intact.

The model applies the existing freshness, eight-quarter, amendment, sector and statement checks. Earlier periods with errors or missing acceptance are held individually for otherwise eligible companies. A failed current gate returns diagnostics only. Review `withheld` before using the company, `trailing_holds` before relying on the TTM and `blocked` for each period. A successful command can report exclusions.

`data issues` groups annual differences once by year and field. It compares each available flow against all four fiscal quarters using the warehouse USD 1 million residual tolerance. A difference above tolerance holds the annual and contributing quarterly periods and blocks the TTM if either four-quarter window overlaps. This extra model check leaves the Phase 2 SQL view intact. Missing source inputs limit the check. A missing comparison is never proof of reconciliation. A derived fourth quarter is not independent corroboration.

For gaps, inspect the retained quarter IDs, missing labels, amendment indicators and matching amendment IDs. A year entirely before the quarter history is marked separately. An empty amendment list can reflect the extract's limited filing list. The unknown-acceptance list deduplicates filing IDs. Recover original documents and verified acceptance records in a separate authorized capture before lifting exclusions. Never overwrite the extract, backdate a correction or substitute the filing day.

## Statements and cash generation

The [statement builder](../../src/aegis/public_data.py) preserves filing identity, period and provenance. Check issuer, CIK, cutoff, filing acceptance and amendments. Difference cumulative year-to-date flows only within comparable fiscal periods. Balance sheet levels are point-in-time. Do not add EPS or balance sheets. [Trailing calculations](../../src/aegis/company.py) compare the last four eligible quarters with the preceding four. Missing or inconsistent periods can withhold results.

Snapshot money is in absolute USD. Free cash flow equals operating cash flow less capital expenditure. Net margin equals profit divided by sales times 100. Sales growth compares trailing sales with prior trailing sales. Margin change uses percentage points. On December 13, 2026 PFE had $63.625 billion sales, $4.033 billion profit and $11.786 billion FCF. Margin was 6.3387%, growth 1.3379% and margin change −9.31472 points. This example is vintage-specific.

## Three different valuation contexts

- [Synthetic analysis](../../src/aegis/finance.py) uses USD millions except per-share amounts. Five end-year flows plus a discounted Gordon perpetuity give enterprise value. Subtract debt, add cash and divide by shares. The terminal rate must be below positive WACC. Profile scores use 100 times a weighted sum of cross-sectional percentile ranks for margin, FCF yield, stability, growth, momentum, bear gap and low volatility. [Settings](../../src/aegis/contracts.py) defines weights and scenarios. Risk uses adjusted-close momentum, annualized sample volatility and the worst decline from a running peak. A five-company sample cannot pass portfolio breadth rules.
- [Company valuation](../../src/aegis/valuation.py) uses absolute USD and fractional rates. CAPM equity cost equals risk-free rate plus beta times equity premium. Beta uses aligned total returns. WACC weights equity cost, after-tax marginal debt cost and preferred cost by market value. Operator scenarios drive annual FCFF, terminal value and an equity bridge. Review each formula, input, unit, assumption and unavailability reason. A historical coupon is not a current funding yield. Financial, property and regulated issuers can require specialist models.
- [Committee evidence](../../src/aegis/ops/evidence.py) includes a separate equity cash-yield sensitivity, subject to freshness and data vetoes. Never treat it as a complete DCF or turn a blocked analysis into a recommendation.

## Inputs and forecasts

From the root after [setup](../getting-started/INSTALLATION.md), `.\aegis.ps1 value PFE` uses frozen evidence. To add private assumptions use `.\aegis.ps1 value PFE --inputs $assumptions --market $market --authorized` only with approved absolute file paths. Match [Inputs](../../src/aegis/valuation.py), including symbol, timezone-aware cutoff and evidence. The [Market schema](../../src/aegis/providers.py) requires compatible total-return data for beta. Never substitute raw prices silently.

For authorized raw daily closes use `.\aegis.ps1 research --csv $prices --authorized`. Use a local CSV with exact header `symbol,date,close,currency,basis`, covered symbols, YYYY-MM-DD dates, unique observations, USD and `raw`. The [forecast](../../src/aegis/forecast.py) compares ARIMA(1,1,0) on log levels, AR(2) and MA(1) on log returns over five sessions. Six walk-forward windows compare terminal absolute error with the last-price baseline. The primary result follows fixed model order. Short histories, stale sessions, large moves or fit errors may withhold results. A historical error score is no guarantee of future accuracy.

## Extended historical ratios

From an installed checkout run `.\aegis.ps1 data ratios MSFT --as-of 2026-12-18T12:00:00Z --json` or substitute forecast for ratios. Both print private JSON offline without credentials, provider cost or persistent writes. Omit the ticker for MSFT, AAPL and PFE. Forecast projects annual flows from trailing margins and comparable growth. Inspect holdouts against persistence and avoid interpreting a single vintage as a live test.

ratios-1 adds additional to each eligible historical-1 period. Inspect issuer withheld and period blocked first. Preserve accessions, vintage, cutoff, calculation time, sources and warnings. VALID describes arithmetic only. Never substitute zero for null. Inspect data issues before requesting an authorized refresh for missing, stale or misaligned facts. Sector holds require specialized models.

Each measure includes the formula and USD inputs. Working capital subtracts current liabilities (currentDebt) from current assets. Cash coverage uses reported equivalents without certifying availability. Debt ratios use only noncurrent long-term debt. Assets over equity and OCF over current liabilities use closing balances. Capex over OCF measures investment intensity. Profit less OCF flags earnings to investigate. FCF over profit measures conversion. Denominators must be positive. Compare like periods only. Quarterly flows are unannualized. Multiples end in x. OCF less capex alone cannot establish FCFF.

### Research functions in aegis.analytics

Synthetic example with USD price, current FCFF in USD millions, annual WACC and terminal growth fractions, debt and excess cash in USD millions and million shares.

    python -c "from aegis.analytics import implied_growth_v1; print(implied_growth_v1(95,100,.10,0,70,20,10))"

Discount five annual FCFFs growing at g and the year-five Gordon value (year-six FCFF divided by WACC less terminal growth). Add excess cash, subtract debt and divide by shares. At zero growth 100 / 0.10 gives 1000 enterprise value and (1000+20-70)/10 gives $95. Bisection solves for g between -50% and +100% with relative price tolerance 1e-9. Use only for positive sustainable corporate FCFF without other claims. Exclude financial and regulated issuers manually. This scalar inversion has no issuer context.

risk_v2 requires a total-return adjusted pandas Series and independent expected daily DatetimeIndex including the opening observation and at least two returns. Momentum is final over initial price less one. Annual volatility uses sample standard deviation of simple returns times square root of 252 assuming stationary uncorrelated returns. Drawdown is minimum price over running peak less one. Outputs are fractions. Verify adjustment basis and cutoff externally. Neither function feeds decisions.
