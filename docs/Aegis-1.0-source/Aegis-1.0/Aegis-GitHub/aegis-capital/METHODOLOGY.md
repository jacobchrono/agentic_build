# Demo model v1

## Grain and lineage

A SHA-256 digest identifies the gzip payload's uncompressed synthetic JSON. Silver Parquet partitions contain one snapshot each. DuckDB unique indexes use snapshot plus KEYS in warehouse.py. batches records actual ingestion time. The synthetic available_at timestamps describe a fictional public clock. They cannot support real historical inference.

    dim_security.security → fact_price_daily, fact_index_membership
    dim_security.issuer → fact_financial_normalized
    snapshot → batches, fact_macro_observation
    security → gold_current → evidence.jsonl → research_claims.jsonl

Security strings identify a single issuer and sector. Membership uses index and half-open effective interval with nullable end. Price grain is security and simulated weekday session, USD per share and volume in shares. Financial grain is issuer and calendar quarter end. Profit means net income. Values are USD millions and shares are millions. Macro rates are fractional per series and observation. Versions add available_at to each observation key. SQL selects the last available version at cutoff. The demo assumes a single membership interval per security. Balance sheet residual tolerance is 0.001 million USD. The stale price limit is five days. Gold Parquet is keyed by run and security. Evidence references the synthetic batch and issuer/security pair, not individual SEC facts.

## Calculations

- Sum the last four distinct contiguous quarters for trailing flows. Growth is trailing sales divided by prior four-quarter sales minus one. Margin is trailing profit divided by sales. For additive cumulative flows in one comparable year, Q1 is unchanged and Q2 through Q4 subtract the preceding cumulative amount.
- FCF equals operating cash flow minus positive capital spending. No cash interest is assumed, allowing a simplified FCFF proxy. Market capitalization equals close times shares. Fixture adjusted and raw closes coincide. FCF yield divides FCF by capitalization. Stability equals one minus debt/assets.
- Scenario cash flow in year t equals FCF times (1+growth)^t. Discount years 1–5 at 10%. Add year-five cash flow times 1.02 divided by (0.10−0.02), discounted five years. Add cash and subtract debt, then divide by shares. No minority interests or nonoperating assets assumed. Bear, base and bull growth are −4%, 4% and 9%. Bear gap is bear value divided by close minus one. WACC is assumed, not estimated. No scenario probabilities.
- Adjusted returns divide consecutive closes and subtract one. Momentum uses 252 sessions. Volatility multiplies full-window sample daily standard deviation by √252. Drawdown is the minimum close/running peak minus one. Q1 return compares March 31 with December 31. No separate dividend adjustment.
- Scores sum average-tie percentile ranks times manifest weights times 100. In order the factors are margin, FCF yield, stability, growth, momentum, bear gap and negative volatility. Missing factors block scoring. Five-name ranks are descriptive only. No sector adjustment, expected return or probability interpretation.
- Mandates require at least 30, 20 and 15 names with 5%, 5% and 8% caps respectively. All fail. The isolated execution test splits USD 100,000 equally at March 27 23:00 UTC, buying whole shares at the next positive-volume open within each fee-inclusive budget. Fees equal 0.001 times traded value. Residual cash earns zero. No slippage, holidays, taxes or real fills. This is a mechanical test outside the three mandates.

## Company and trailing financial measures

SEC submissions provide the business city and jurisdiction, SIC and the latest eight 8-K or 8-K/A entries accepted by the cutoff. The dashboard shortens item labels for navigation. See the accession for exact disclosure text. Official corporate or investor-relations domains are maintained per ticker in company.py.

Require eight sequential fiscal periods, 80–119 days between quarter ends and 350–380 days between equivalent quarter ends. Exclude delayed coverage. Sum four quarterly revenue, net income, operating cash flow and free cash flow observations separately. Never replace a missing input with zero. A flagged reconciliation break or amendment suppresses that window. Inconsistent common-income definitions suppress the affected profit comparisons. TTM net margin equals 100 times net income divided by revenue. TTM revenue growth equals 100 times current revenue divided by prior four-quarter revenue less 100. Margin change equals the difference in percentage points. Return on assets equals 100 times trailing profit divided by average total assets at this quarter end and one year earlier.

## Private operating review v1

Check missing comparisons and delayed coverage first. Next flag nonpositive trailing net income. Otherwise classify the signs of TTM revenue growth and margin change, treating zero as no improvement. Compare the latest quarterly revenue growth with the overlapping trailing growth rate in percentage points. For nonbanks with positive profit, cash conversion equals 100 times free cash flow divided by net income. Bank questions emphasize capital and asset quality. These rules are uncalibrated research prompts. The model cannot change the operating assessment.

## Private log ARIMA v1

The input is the latest 100 consecutive raw USD closes. Use the XNYS session calendar for ordinary US equities on both covered exchanges, including holidays and early closes. Allow an hour after the scheduled close for finalization. Reject missing, nonpositive, nonfinite or duplicate observations, unfinished sessions, a constant initial sample and absolute daily changes of at least 35%. This last filter flags possible corporate actions and can also exclude real large moves. Smaller actions can pass. Inspect actual actions separately. The API adapter also checks symbol, timezone, OHLC bounds and positive integral volume.

Define x(t) = 100 × ln(close(t)). Fit ARIMA(1,1,0) without drift via statsmodels maximum likelihood. The first difference of x equals phi times its previous difference plus a zero-mean innovation. The order is fixed before evaluation. For horizons 1 through 5 trading sessions, exponentiate the log forecast divided by 100 for the conditional price median. Apply the same transformation to each pointwise 95% prediction bound. These are Gaussian model intervals conditional on estimated parameters. They exclude parameter uncertainty, event jumps and dividends. They are neither guaranteed coverage nor a joint five-day band.

Fit six expanding windows with 70, 75, 80, 85, 90 and 95 observations. Compare each fifth-session median to the actual terminal close. Mean absolute error in USD equals the sum of absolute differences divided by six. Repeat for an unchanged last-close forecast. Refit on 100 observations for the forward path. No tuning, price target, portfolio return or historical index performance is inferred. Explicitly review failures against the benchmark.

## Return models v2

The AR(2) fits the last two lags of 100 times daily log returns. MA(1) fits a single lagged innovation. Both set the intercept to zero. Cumulative predicted returns plus the last log price give log-level medians. For each horizon the forecast variance is the innovation variance multiplied by the sum of squared cumulative impulse-response coefficients up to that horizon. Exponentiate the central path and the pointwise Gaussian bounds after dividing by 100. Use the same six walk-forward origins as ARIMA. Keep failed fits visible. The additional simple averages use the last 20 and 50 raw closes.

## Private committee valuation

All private issuer cash flows and prices use raw USD. Let C equal trailing operating cash flow less eligible capital expenditures, divided by a single positive SEC cover-page share count from the latest filing. This count can differ from diluted weighted-average shares. Let P be the dated close and y the latest ten-year Treasury par yield in percent. The illustrative required yield r equals (y + 2) / 100. The two-point premium is a scenario assumption without empirical calibration. The trailing cash yield is 100 × C / P in percent. The no-growth capitalization sensitivity in USD per share is C / r, with downside 0.8 × C / (r + 0.01) and upside 1.1 × C / (r − 0.01). Do not interpret either shock as an observed outcome. Values exclude debt refinancing, dilution, stock splits, reinvestment adjustments and terminal growth. Analysts must inspect corporate actions and issuer-specific cash flow definitions. No implied value is provided for JPM, experimental coverage, missing prices or shares, or nonpositive cash flow.

For the private price window, annualized volatility equals 100 times the sample standard deviation of consecutive daily log returns times √252. Maximum drawdown in percent is 100 times the lowest close divided by its running peak minus 100. The scorecard counts successfully fitted models whose walk-forward mean absolute error is strictly below the unchanged-close baseline.

Current review gates block a missing comparison, unavailable valuation, new unreconciled filing, future dates, a snapshot or curve over seven days old, a quarter over 155 days old, shares over 135 days old, a close over four days old, drawdown below negative 35%, and recent 8-K items 1.03, 4.02 or 3.01. These are conservative operational thresholds, not estimated risk limits. Separate model verdicts, unsupported numerical assertions and incomplete accounting records can block review too. Model opinions remain unverified even after deterministic checks.

## Company bond sample

The separate bonds.json snapshot uses SEC Form NPORT-P for Vanguard Total Bond Market Index Fund, series S000002564, accession 0000794105-26-000385, dated September 30, 2026. It covers a subset of securities. The issuer mapping in bonds.py matches exact names and LEIs. Chevron has no reported LEI in this filing. LIN and SLB use individually identified subsidiary issuers. The filter keeps long USD corporate debt positions with principal units, fixed coupons, no default and maturity after the reporting date. Repeated security identifiers fail the build. Each bond row records the maturity date, annual coupon in percentage points and the restricted security flag. No market yield is inferred from coupon rates or fund positions.

For TSLA, the source is Note 8 of its September 30, 2026 Form 10-Q. The two non-recourse asset-backed note groups show unpaid principal in USD millions, contractual interest rate ranges and maturity ranges. They are separate from the fund sample. The group figures include no revolving facilities or finance leases.

Run `uv run python -m aegis.bonds --online` from the Python directory to download the four reviewed SEC sources, validate their pinned SHA-256 hashes and produce outputs/public/bonds.json. Omit --online to replay the cache. Compare the candidate with ../../docs/bonds.json before release. For a new reporting period, review the filing identities, issuer and subsidiary mappings, note table and source hashes before updating the pinned inputs and tests.

Run `python scripts/check_bond_views.py` in an environment with Python Playwright and Chromium to check the local Pages files. The script starts a temporary loopback server, switches every ticker in both reporting modes and checks Treasury comparisons at three viewport widths. It also checks that financials and Treasury yields remain available when the bond file fails to load.
