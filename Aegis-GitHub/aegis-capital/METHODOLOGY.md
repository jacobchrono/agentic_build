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
