# Reading financial outputs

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
