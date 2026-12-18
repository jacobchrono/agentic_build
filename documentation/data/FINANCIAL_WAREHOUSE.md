# Inspect the financial warehouse

The [historical performance model](../financial-models/FINANCIAL_METHODOLOGY.md) adds a separate reconciliation of gross profit, operating income and free cash flow. Check `data issues` for those holds even if the base warehouse reports a trailing result. Capture times, cutoff receipts and lineage acceptance timestamps are normalized to UTC when reopening an isolated copy.

Use this private review path after [installation](../getting-started/INSTALLATION.md). Work from the checkout root. The offline launcher reads the approved filing and rate extract into an isolated DuckDB and closes it after each command. It works without a private home, provider keys, HTTP, hosted models or quotas. The separate bond sample appears in present-day summaries. No website output or operational database changes occur.

## Inspect first

```powershell
.\aegis.ps1 data status
.\aegis.ps1 data inventory
.\aegis.ps1 data sources
.\aegis.ps1 data coverage --json
.\aegis.ps1 data freshness
.\aegis.ps1 data company PFE
.\aegis.ps1 data financials PFE
.\aegis.ps1 data history PFE
.\aegis.ps1 data quality PFE
.\aegis.ps1 data lineage PFE revenue
.\aegis.ps1 data lineage PFE fcf
.\aegis.ps1 data validate
.\aegis.ps1 data refresh --dry-run
.\aegis.ps1 data financials PFE --as-of 2026-12-14T00:00:00Z
```

Results use indented JSON. Add `--json` for one line. The optional symbol filters coverage, freshness and quality. Status and validate run identical checks and summarize exceptions. A successful exit means the inspection ran. Review error events, missing fields, warnings and withheld issuers before use. Inventory adds SQL column types. Sources shows the existing adapter policy. Company includes source receipts and bond context. Financials shows latest FY, quarter and trailing results. History includes prior periods. Lineage lists quarterly amounts newest first with accessions, concepts, prior references and quality exceptions. Revenue and net_income alias sales and profit. Absent fields mean unavailable. An empty TTM carries withholding reasons. Missing metric results in a nonempty TTM mean insufficient inputs or inapplicability.

```powershell
$health = .\aegis.ps1 data coverage --json | ConvertFrom-Json
$health.coverage | Sort-Object completeness_pct | Format-Table symbol,latest,completeness_pct,errors,ttm_ready
```

## Build and inspect a separate review copy

Only `build` persists data. Choose an existing private parent with owner-only permissions on encrypted local storage, outside the project, public folders, operational data and synchronized locations. Back up prior evidence first. Allow at least 50 MB for the sample, staging and a separate recovery copy. Never reuse an existing destination. Keep the exact input files, Git commit, local changes and lock with your records.

```powershell
$review = Join-Path $HOME ("AegisReview-" + [guid]::NewGuid())
.\aegis.ps1 data build --destination $review
if ($LASTEXITCODE) { throw 'Stop and retain the failed directory for inspection' }
$db = Join-Path $review 'financial.duckdb'
Get-FileHash $db
& .\.venv\Scripts\python.exe -c "import sys,duckdb; c=duckdb.connect(sys.argv[1],read_only=True); print(c.sql('select metric, count(*) from validated_facts group by metric order by metric'))" $db
```

Build imports the same cached extract used by validate. Bonds remain separate. Inspection commands continue to use the checkout. No production cutover. To rehearse recovery, close the connection and all writers. Stop if a journal remains. Choose fresh destinations on approved private storage. Save the receipt separately.

```powershell
if (Test-Path "$db.wal") { throw 'Wait for a clean checkpoint' }
$backup = Join-Path $HOME ("AegisBackup-" + [guid]::NewGuid() + '.duckdb')
$restored = Join-Path $HOME ("AegisRestore-" + [guid]::NewGuid() + '.duckdb')
[IO.File]::Copy($db,$backup,$false)
[IO.File]::Copy($backup,$restored,$false)
if ((Get-FileHash $db).Hash -ne (Get-FileHash $restored).Hash) { throw 'Restore mismatch' }
```

Use independent encrypted media for durable backup. Repeat the read-only query against the restored path. Compare counts, period coverage, accession IDs, exceptions and trial metric values. Retain originals. To revert, close the review copy and resume the prior checkout and private home. The [home backup](../operations/BACKUP_AND_RECOVERY.md) covers different state.

## Architecture and dictionary

[Schema and implementation](../../src/aegis/financial.py) define version `snapshot-1`. Primary keys include the complete capture hash. No automatic upgrades of populated catalogs. Back up before changing versions and rebuild in a fresh store. Only use trusted Aegis extracts in this contract.

```mermaid
erDiagram
    captures ||--|{ evidence_sources : identifies
    captures ||--|{ companies : observes
    companies ||--|{ listings : maps
    companies ||--|{ periods : reports
    periods ||--|{ facts : contains
    periods ||--o{ exceptions : flags
    captures ||--|{ curves : dates
```

Read each relationship within a vintage. A listing observed now cannot establish an earlier ticker owner. Never join companies by symbol alone across captures.

| Relation | Grain and meaning |
| --- | --- |
| captures | Bronze original snapshot bytes, SHA-256 vintage, unique UTC capture, transformation and local import times. These bytes are an extract. Raw SEC documents require separate permitted archives. |
| evidence_sources | One source key per capture, pinned URL, asserted SHA-256 and UTC retrieval. Listing, SYMBOL-sub, SYMBOL-facts or curve year. Hash syntax and URL are checked. Original responses cannot be authenticated without the archive. |
| companies, listings | Silver company keyed by padded CIK with display name, sector, SIC and industry. Listing ID combines CIK, venue and symbol per capture. Only approved identities and NYSE or Nasdaq. Missing or conflicting identities abort the batch. No enduring share-class or subsidiary identifier is inferred. |
| periods | CIK, end date and fiscal label Q1–Q4 or FY. Accession, filing day, nullable acceptance time and JSON metadata preserve start where known, form, amendment, definition flags and quarter derivation. |
| facts | One metric per period, double amount, unit, concept candidate or formula, snapshot/difference/calculated basis and optional prior accession. Original JSON preserved. Numeric range limited to finite values within ±2^53. |
| curves | One date and tenor per capture. Treasury par yield in percentage points, nullable, no interpolation. Divide by 100 for a fractional rate. No release clock, zero curve or borrowing spread inferred. |
| exceptions | One dated issuer-period rule event. Errors exclude the period. Warnings identify incomplete checks. Missing acceptance independently prevents validation. One period can have several events. |
| validated_facts | Gold view with capture and filing metadata. Excludes errored periods and unknown acceptance. Select a single vintage before aggregating. No freshness or suitability guarantee. |

Long facts preserve differing issuer concepts without wide null-filled tables. The view avoids a second physical fact copy. Use Parquet only for authorized portable subsets with a retained manifest. SQLite continues to own operational state. The [synthetic pipeline](../../src/aegis/warehouse.py) uses its own snapshots, fictional identifiers and USD millions. Never append it to this store.

## Definitions and restrictions

[statement_tags and periods](../../src/aegis/public_data.py) define the source mapping. Use issuer-specific Revenues or contract revenue and the alternate flag where present. JPM uses revenue net of interest expense, interest and fees. Profit can represent common income as flagged. A tag is a mapping candidate when the original context is absent. Quarterly flags can originate from a cumulative filing. Verify against raw XBRL before relying on the exact tag. This is a US GAAP extract, with no universal IFRS mapping.

* Absolute USD flows include sales, gross profit, operating income, profit, operating cash flow, capex outlay, dividends, repurchases, net interest and noninterest revenue. EPS is diluted USD per share. Never sum EPS. Positive capex can represent productive assets or PP&E. FCF is OCF less capex. Banks have no industrial FCF. Cover shares cannot substitute for weighted-average shares.
* Instant USD fields include assets, reported balance total, liabilities, parent and consolidated equity, cash, current assets, **currentDebt meaning all current liabilities**, **debt meaning noncurrent long-term debt**, inventory and temporary or redeemable equity. Never sum balances across dates.
* Preserve source quarters. Existing extraction differences comparable same-start cumulative flows for Q2 and Q3, and FY less Q3 YTD for Q4, excluding EPS and amended pairs. Check prior accession and fiscal order. Typical gaps span 80–100 days with longer retail residuals. Review accepts 80–119 days between ends and 350–380 days per fiscal year. Check four aligned quarters against annual sales, profit, OCF and capex where present. Missing components leave the check unavailable. Never fill with zero.
* Compare assets to reported total and to liabilities plus consolidated equity where available, otherwise parent equity, plus applicable temporary and redeemable balances. Residual tolerance is USD 1 million following the existing extract, with relative tolerance 1e-12 on direct total comparisons. FCF tolerance is one cent and margin tolerance 0.00001 percentage points. Reject nonpositive sales or assets, negative capex, breaks and amendments for analytical use. Bank FCF is blocked. Full cash bridge, EPS denominator and expense reconciliation need additional fields.
* [Trailing rules](../financial-models/FINANCIAL_METHODOLOGY.md) require eight sequential observations for two comparable windows. Add four flows, calculate ratios from totals, compare year-over-year revenue and subtract margins in points. ROA uses trailing profit over mean opening and closing assets. Round to five decimals. Recheck the stored TTM. The review adapter withholds on missing acceptance or errors anywhere in those quarters. This can be stricter than the historical dashboard.
* Completeness is present cells divided by expected quarterly cells across sales, profit, assets, cash, liabilities, debt, op, ocf, capex and fcf. JPM uses sales, profit, assets, interest and fees. This measures presence only. See exceptions for usability. Calendar-day review limits are 155 for statement end, seven for capture and curve, 92 for bond sample. These operational reminders do not establish timeliness under filing rules. Preserve all [committee vetoes](../agents/AGENT_OPERATIONS.md).
* Bond rows are maturity, contractual coupon percent and restriction flag of a sampled fund position. Grouped Tesla notes use principal in millions, rate and maturity ranges. Neither establishes a complete debt schedule, verified parent obligation or current yield.

## Point-in-time and developer access

Use `--as-of` with an explicit timezone for inspection. The entire extract must already exist by that instant. Filing date, acceptance, collection and import are distinct. Exact investor dissemination is unverified. The current single vintage cannot answer earlier cutoffs. Historical rows remain visible for audit. Exclude unverified rows from modeling. Bond collection time is unknown so cutoff queries omit the sample.

```python
import duckdb
from aegis.financial import ingest, inspect_capture, lineage, statement_inputs
from aegis.paths import SNAPSHOT
from aegis.valuation import statements

with duckdb.connect() as db:
    vintage = ingest(db, SNAPSHOT.read_bytes())
    report = inspect_capture(db, "2026-12-14T00:00:00Z", vintage)
    print(lineage(db, report, "PFE", "fcf"))
    print(statements(statement_inputs(report, "PFE")))
```

In an isolated review connection ingest each approved complete vintage separately. Identical bytes are a no-op. A different payload with the same capture timestamp is ambiguous and rolls back. Use the latest whole capture at or before the cutoff, or pin a hash. Store genuine replacements as new captures. Never edit the old file or assign an invented timestamp. There is no automatic SEC amendment reconstruction or live switch. Agents receive quality metadata on new packets. Legacy reports, prices and valuation assumptions keep their existing inputs.

Use `providers.load_local` only for approved Market or Macro files. Require explicit timezone-aware availability in original inputs. `market_as_of(frame, security, start, cutoff)` returns raw OHLC, adjusted close and volume for completed XNYS sessions after a one-hour buffer. Select the last known version per session. Reject gaps, duplicates, invalid OHLC, negative volume or premature observations. Raw close changes above 35% in magnitude set review_action for corporate-action investigation. Never auto-adjust. `macro_as_of(frame, cutoff)` selects the latest eligible vintage and availability for each series and observation, rejecting conflicting units and duplicates. Use the existing private roster for effective intervals, knowledge dates and overlap quarantine. No constituents, quotes or macro history are supplied by these helpers.

## Governance and refresh

Dry-run proposes a listing check for an old capture, submission checks for stale statements or capture, and a Treasury check for an old curve. Inspect filing changes before conditional Company Facts requests. No retries, quota use or connected executor in this path. Existing [authorized capture](DATA_MANAGEMENT.md) is a separate full operation. Stop on denial, changed terms or quota uncertainty. Preserve failed evidence privately. Never export a private review database to Pages.

The [SEC guidance](https://www.sec.gov/about/developer-resources) sets an aggregate 10 requests per second ceiling. Retain the slower local pacing and declared contact. [Alpha Vantage](https://www.alphavantage.co/support/) describes a standard free allowance of 25 requests per day for most datasets. Verify endpoint entitlement separately. Finnhub requires credentials and plan confirmation, especially candles. [FRED](https://fred.stlouisfed.org/docs/api/api_key.html) requires a key. FRED and ALFRED remain proposals. No purchase or storage, automation or redistribution right is inferred from access. Recheck licenses, robots policies, attribution, account quotas, retention and redistribution before any new use.
