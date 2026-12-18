# AEGIS CAPITAL

## Infrastructure, Architecture, and Systems Engineering Review

A Comprehensive Guide to the Design, Operation, Maintenance, and Continued Development of an Investment Research Platform

> Prepared for Jacob Clement   •   December 17, 2026   •   Version 1.0

main   /   de4870815a7fa5bd2305e646c9e560bdcf1cc72c

Private technical review   /   Local distribution only

# Contents

1    Executive summary   · p. 5

2    What one maintainer owns   · p. 6

3    Where execution happens   · p. 9

4    Finding the right directory   · p. 11

5    Acquiring evidence   · p. 14

6    Three evidence paths   · p. 16

7    Who makes decisions?   · p. 20

8    From statements to economics   · p. 25

9    From evidence to a stance   · p. 31

10    Outputs and their readers   · p. 33

11    What happens in a browser   · p. 35

12    Offline capability matrix   · p. 36

13    Git history and deployment   · p. 38

14    What the tests established   · p. 39

15    Disclosure boundaries   · p. 41

16    Growth and cost scenarios   · p. 43

17    Failure triage   · p. 45

18    Pfizer from accession to note   · p. 47

19    Stabilization priorities   · p. 49

20    Current architecture   · p. 50

21    Windows • locate and inspect   · p. 52

22    Learning path and exercises   · p. 57

A    Questions the Owner of Aegis Should Be Able to Answer   · p. 59

B    Documentation discrepancies   · p. 64

C    Glossary • Software foundations   · p. 66

# List of figures

1    Five-minute system map · p. 5

2    Physical lines by language · p. 6

3    Physical lines by responsibility · p. 6

4    Where maintenance effort goes · p. 7

5    Largest source files · p. 7

6    Most imported internal names · p. 8

7    C4 context · p. 9

8    C4 containers · p. 9

9    C4 components · p. 10

10    Code view of the demo · p. 10

11    Repository structure · p. 11

12    Acquisition channels · p. 14

13    Batch transformations · p. 16

14    Lineage of an operating note · p. 16

15    DuckDB relationships · p. 17

16    Operations SQLite relationships · p. 18

17    Demo SQLite record · p. 18

18    Investment firm analogy · p. 20

19    Actual execution · p. 20

20    Bounded decisions · p. 23

21    Dependencies of per-share value · p. 25

22    Operating decision · p. 31

23    Recommendation gate · p. 32

24    Reporting destinations · p. 33

25    Browser to data · p. 35

26    Offline profile · p. 37

27    Deployment sequence and break · p. 38

28    Quality checks · p. 39

29    Public and private material · p. 41

30    Trust boundaries · p. 41

31    Recovery choices · p. 45

32    Pfizer sequence · p. 48

33    Current system at this commit · p. 50

34    Proposed future state · p. 51

# List of tables

1    Directory ownership · p. 11

2    From entry to research · p. 12

3    From models to operations · p. 13

4    Provider boundaries · p. 15

5    Grain and time keys · p. 17

6    Consequences of lost state · p. 19

7    Research mandates · p. 21

8    Control mandates · p. 22

9    Offline roles and limits · p. 24

10    Cash capitalization cases · p. 28

11    Profile weights in percent from contracts.Settings · p. 30

12    Positive-profit operating branches · p. 31

13    Output register · p. 33

14    Offline capability matrix · p. 36

15    Tests in A/tests · p. 40

16    Illustrative load by universe · p. 43

17    Acquisition incidents · p. 45

18    Operational incidents · p. 46

19    Pfizer reconciliation in USD millions · p. 47

20    First decisions · p. 49

21    Roadmap for one maintainer · p. 51

22    Classification guide · p. 65

23    Definitions 1 · p. 66

24    Definitions 2 · p. 67

25    Definitions 3 · p. 68

# 1   Executive summary

Aegis gives a researcher a common view of company filings, cash generation and borrowing conditions. Its most useful question is simple. When sales rise, did earnings and cash keep pace? A saved financial dashboard can answer much of that question for 56 selected issuers. It cannot establish what their shares are worth today.

> 3 / 5   Functional prototype. The scale runs from concept through prototype, functional prototype and operational internal application to production-ready service. The saved evidence and six targeted checks support level three. A clean installation, repeatable refresh and independently checked live decisions remain open.

The project combines three products. A reader can compare historical statements and Treasury yields. A student can inspect a fictional five-company investment process. An operator can prepare private notes and, with extra infrastructure, route evidence among model-assisted reviewers. These paths share code and financial concepts but have different inputs.

## Figure 1   Five-minute system map

![Five-minute system map](diagrams/figure-01.png)

Read each row left to right. SEC + Treasury [external] leads to Analyst.  Why it matters  The analyst can start with the saved record without paying for inference.  Watch for  A recently opened page can still show an old filing.

The original virtual-firm ambition in MASTER_SPEC.md is strongest in the separation of evidence, interpretation and approval. For an employer, the defensible achievement is a traceable research prototype with explicit failure conditions. There is no demonstrated investment performance.

> First decision   Preserve the release privately and recover its install materials before expanding coverage. The checked-in release is under a potential website directory. The root launch paths have changed.

# 2   What one maintainer owns

The checkout on main at de4870815a7fa5bd2305e646c9e560bdcf1cc72c contained 243 tracked files in 27 non-root ancestor directories. Their working files totaled 5,567,850 bytes. This excludes Git history, ignored files and this review. FILES.csv records each path.

Two sets of 116 tracked release files match byte for byte. Count one set to estimate editing effort. Counting both would charge maintenance twice for the same source. The release contains 18,159 physical code lines including tests, scripts, blank lines, comments and markup. Of these, 15,147 are outside tests. Both trees together contain 36,318 lines by this definition. Container recipes and configuration are counted separately.

## Figure 2   Physical lines by language

![Physical lines by language](diagrams/figure-02.png)

Read by bar length. Largest entry is .py.  Why it matters  Python carries the financial and workflow rules. CSS and JavaScript still account for substantial interface work.  Watch for  Line counts include formatting and cannot measure difficulty.

## Figure 3   Physical lines by responsibility

![Physical lines by responsibility](diagrams/figure-03.png)

Read by bar length. Largest entry is operations.  Why it matters  Operations is larger than the core research package. Budget time for state and recovery.  Watch for  Directory ownership approximates responsibility. Shared services span boundaries.

# 2   Size and concentration

audit.py uses Git paths, physical split lines and the Python syntax tree. The reference release contains 70 Python files, 439 function definitions including nested functions and methods, 43 classes and 107 test definitions across 20 test files. Parameter combinations can generate more cases. Ten configuration files include ignore files, lock, project, container, environment and workflow definitions. Eighteen Markdown files belong to this release.

The 17 runtime requirements plus pytest and Ruff are direct declarations. uv.lock has 74 package records. Removing 19 direct names and the project leaves 54 other records, a proxy for indirect dependencies across environments. The build backend setuptools is separate. No virtual environment or wheel code enters these counts.

## Figure 4   Where maintenance effort goes

![Where maintenance effort goes](diagrams/figure-04.png)

Read by bar length. Largest entry is application + scripts.  Why it matters  Tests and manuals help a single owner retain context.  Watch for  A long test can exercise just one scenario.

## Figure 5   Largest source files

![Largest source files](diagrams/figure-05.png)

Read by bar length. Largest entry is ops/ui/style.css.  Why it matters  Read valuation.py in financial stages. Split interface work along user actions.  Watch for  Minification or expanded formatting can change this order.

# 2   Coupling and coverage

An import is a module asking another module for code. Counting distinct importing package files by final imported module name approximates where a change can spread. This excludes test imports, runtime dispatch and dependencies embedded in templates. It cannot establish absence of cycles.

## Figure 6   Most imported internal names

![Most imported internal names](diagrams/figure-06.png)

Read by bar length. Largest entry is store.  Why it matters  A store schema change deserves broader testing than an isolated display change.  Watch for  Relative imports and re-exports can hide actual dependency direction.

The two JSON snapshots and source register total 1,384,411 bytes per release. The snapshot contains 56 issuer records across 22 sector labels and 486 yield observations. The bond file carries 1,083 individual entries plus a separate Tesla disclosure. This measures populated dashboard coverage. The private roster can accept more identifiers, but a roster is no proof of financial coverage.

The source register contains 12 entries including installation and local inference. Count six financial feeds by interface (three SEC routes, Treasury, Finnhub and Alpha Vantage). News, widgets and links have separate permissions. No populated private warehouse was identified in the checkout. The external user home was outside this census.

For planning, distinguish five predictive or valuation families (two discounted cash flow paths counted together, cash capitalization, comparables, fixed-order time series and unchanged close), three audience rank profiles, two role systems and one unique packaged automation definition. Chapters 7–10 break these into executable variants and output families. No persistent job count was observable.

# 3   Where execution happens

Think of the website as a circulated statement and the console as the working papers in the office. A static site serves existing files. A running Python process can inspect local state, compute results and accept requests. Closing that process ends those services.

C4 describes software at successive scales. Context shows people and outside systems. Containers here mean separately running programs or stores. Components and code show the responsibilities inside a program. Docker packaging is a separate use of the word container.

## Figure 7   C4 context

![C4 context](diagrams/figure-07.png)

Read each row left to right. Providers [external] leads to Operator.  Why it matters  Hosting and analysis have independent lifetimes.  Watch for  The Git checkout cannot establish current Pages settings.

## Figure 8   C4 containers

![C4 containers](diagrams/figure-08.png)

Read each row left to right. Browser leads to SQLite.  Why it matters  No managed database is necessary for a single host.  Watch for  Closing the host stops the local server and workers.

# 3   A modular Python application

The best description is a modular monolith with batch pipelines, a static client and optional cooperating processes. Most Python modules ship together. Workers coordinate through a local database. A model service can be separate. There is no evidence of a fleet of independently deployed financial microservices.

## Figure 9   C4 components

![C4 components](diagrams/figure-09.png)

Read each row left to right. offline.py leads to pipeline.py.  Why it matters  The launcher selects a product. It never implies every other job also ran.  Watch for  There are two offline.py files with different responsibilities.

## Figure 10   Code view of the demo

![Code view of the demo](diagrams/figure-10.png)

Read each row left to right. fixtures leads to analyze.  Why it matters  pipeline.run joins computation to document rendering.  Watch for  The private committee does not consume these synthetic ranks as real recommendations.

# 4   Finding the right directory

Path key used throughout this report and inventories

R = docs/Aegis-1.0-source/Aegis-1.0/

A = R + Aegis-GitHub/aegis-capital/

S = A + src/aegis/

Bare Python filenames denote S unless prefixed. Tests and project manuals are under A. The second R is under docs/Aegis-1.0-linux-x86_64/Aegis-1.0/. Both trees are tracked and potentially readable wherever the repository or outer docs tree is shared.

## Figure 11   Repository structure

![Repository structure](diagrams/figure-11.png)

Read each row left to right. Git root leads to R.  Why it matters  Use R/docs for the intended static assets and S/ops for private logic.  Watch for  Serving outer docs could expose archives and source.

## Table 1   Directory ownership

| Location | Maintained content | Boundary and dependency |
|---|---|---|
| Root | README, Docker files | Old paths. Check before builds. |
| docs/ | Release kits, bundle, policy | Distribution material. Keep secrets out. |
| R/docs | HTML, CSS, JS and generated JSON | Browser and library read this. No private drafts. |
| A/scripts, tests | Checks and synthetic cases | Developer tools. Exclude real accounts. |
| S/ops/ui | Console templates and scripts | Private server supplies data. |
| AEGIS_HOME | Generated private state | Outside Git. Back up separately. |

The empty root Aegis-GitHub/aegis-capital path does not supply a package. Two tracked copies invite drift. Compare them before deciding which to edit. No directories were moved.

# 4   The 25 Files I Should Understand First

Read down the rows. The input column identifies the contract to preserve. SYSTEM_INVENTORY.csv adds imported modules and exact definition lines.

## Table 2   From entry to research

| Order and file in S | Responsibility | Key input | Change risk | Check |
|---|---|---|---|---|
| 1  network.py | Block outbound calls | socket | External traffic | Inspect default flag |
| 2  cli.py | Choose analysis mode | arguments | Wrong path runs | Check command choices |
| 3  pipeline.py | Stage demo outputs | fixtures | Incomplete draft | Validate manifest |
| 4  providers.py | Supply typed fixtures | local records | Wrong population | Compare keys |
| 5  warehouse.py | Store vintages | batches | Time leakage | Test cutoff |
| 6  finance.py | Compute ranks | frames | Changed rankings | Run test_math |
| 7  contracts.py | Constrain settings | configuration | Invalid weights | Inspect defaults |
| 8  agents.py | Check claims | ledger | Unlinked assertion | Run test_veto |
| 9  report.py | Render Excel and Word | metrics | Bad cell types | Reopen workbook |
| 10  public_sources.py | Collect approved files | URLs | Missing facts | Count endpoints |
| 11  public_data.py | Align statements | facts | Wrong periods | Compare accession |
| 12  company.py | Compute trailing results | quarters | False growth | Sum four periods |

When tracing a defect, start at the wrong output and walk these dependencies backwards. Preserve the original input and cutoff before changing any code.

# 4   Reading order continued

Read down the rows. The input column identifies the contract to preserve. SYSTEM_INVENTORY.csv adds imported modules and exact definition lines.

## Table 3   From models to operations

| Order and file in S | Responsibility | Key input | Change risk | Check |
|---|---|---|---|---|
| 13  research.py | Classify operations | snapshot | Wrong label | Trace sign branch |
| 14  forecast.py | Fit price models | closes | Misleading path | Compare baseline |
| 15  valuation.py | Price future cash | assumptions | Wrong valuation | Check terminal rate |
| 16  ops/evidence.py | Freeze review inputs | snapshot | Missed veto | Check ages |
| 17  ops/engine.py | Order assignments | tasks | Skipped control | Replay stages |
| 18  ops/claims.py | Check citations | packet | False support | Compare IDs |
| 19  ops/model.py | Limit model calls | role config | Unbounded cost | Inspect receipts |
| 20  ops/store.py | Persist transitions | SQLite | Lost history | Integrity check |
| 21  ops/cli.py | Operate queue | commands | Idle tasks | Read history |
| 22  ops/web.py | Authenticate views | credentials | Exposure | Check bind |
| 23  ops/library.py | Serve local assets | allowlist | Broken dashboard | Inspect asset list |
| 24  ops/recovery.py | Restore state | backup | Lost evidence | Restore to new home |
| 25  offline.py | Manage local profile | private home | Wrong state | Run doctor |

Read S/offline.py beside R/offline.py. The latter selects the interpreter and restricts the environment before importing the package. Starting at the package alone can obscure why a provider is disabled.

# 5   Acquiring evidence

An application programming interface (API) defines a structured request and response. Here the public collector works like a filing clerk with an approved address list. It requests a listing, two records for each issuer and two calendar years of Treasury curves. For 56 issuers that is 115 endpoint entries, matching the saved source count. Additional policy checks, archive requests and retries are separate.

S/public_sources.py endpoints and collect build the list, take a writer lock, digest raw bytes, compress each distinct object and save a timestamped source manifest. Repeated identical data can reuse disk space even when collection repeats a request. A hash detects changes but cannot verify the provider's accounting.

## Figure 12   Acquisition channels

![Acquisition channels](diagrams/figure-12.png)

Read each row left to right. EDGAR [external] leads to Gzip cache.  Why it matters  The public issuer list can work without a market-data subscription.  Watch for  Private prices have different permissions from public statements.

request checks network permission. Sequential pacing uses 0.55 seconds. Up to three attempts apply to selected server or transport failures with exponential waits. Denial or an explicit Retry-After stops this path. A failed batch can leave individual objects without a final complete manifest.

Use the manifest retrieval time, filing acceptance and period end together. An accepted September statement acquired in December does not describe December operations. No remote requests were made for this review.

# 5   Permissions and stale inputs

Read DATA_SOURCE_INVENTORY.csv as an access register. It extends S/source_policy.csv with triggers, failure handling and internal sources. Its December 17 robots observations and provider limits describe repository records. No independent terms verification was performed.

## Table 4   Provider boundaries

| Channel | Access and failure boundary | Refresh implication |
|---|---|---|
| SEC listing, facts, submissions | Fixed JSON addresses, declared contact | Reconcile CIK and forms at cutoff. |
| SEC archives | Reviewed bond exhibits with pinned hashes | Replace mappings and dates together. |
| Treasury | Official XML curve | Check observation date separately. |
| Finnhub | Secret header, plan permission, 1.1 s client spacing | Check candle rights and missing windows. |
| Alpha Vantage | Key in request, policy records 12 s spacing | Avoid URL logs. Validate raw closes. |
| RSS and widgets | Google feed restricted. Widgets user initiated. | Exclude from valuation evidence. |
| Manual membership | SP500 or DJIA dated input | Preserve exited members and license. |

A robots file expresses automated retrieval preferences. API terms govern access conditions. Copyright concerns reuse of protected material. Permission to redistribute is a separate question even for a successful authenticated call. Check all four before distributing a derived dataset. robots.py supplies rules and checks, while network.py supplies a process boundary. Neither establishes legal clearance.

No active FRED integration was identified. The synthetic macro table and actual Treasury curves solve different problems. Company websites are curated links. A historical roster is supplied by an operator, so current listings cannot reconstruct every prior constituent.

# 6   Three evidence paths

Data lineage means being able to follow a number back to its source. The public path resembles a statement reconciliation. The demo path resembles a training ledger. Private research freezes a packet so that later reviewers can inspect what was available to a particular assignment.

## Figure 13   Batch transformations

![Batch transformations](diagrams/figure-13.png)

Read each row left to right. Raw bytes leads to Silver Parquet.  Why it matters  Parquet groups typed values by column for analytical reads. Bronze retains original payloads.  Watch for  The demo archive cannot reconstruct missing live SEC source files.

## Figure 14   Lineage of an operating note

![Lineage of an operating note](diagrams/figure-14.png)

Read each row left to right. Company facts leads to snapshot.json.  Why it matters  public_data.periods and company.trailing bridge the public and private views.  Watch for  Broken periods suppress comparisons. A report timestamp alone cannot repair them.

# 6   The analytical catalog

DuckDB is an embedded SQL engine. In the demo it acts as a searchable ledger of historical batches. warehouse.init creates batches and replaces source_registry. _store creates fact tables from incoming columns. A unique index prevents repeated keys. Relationships shown here are logical joins, without declared foreign keys on the financial facts.

## Figure 15   DuckDB relationships

![DuckDB relationships](diagrams/figure-15.png)

Read each row left to right. batches leads to fact_price_daily.  Why it matters  A security is a traded instrument. The issuer is the reporting company.  Watch for  Joining issuer figures to multiple securities can double count cash.

## Table 5   Grain and time keys

| Table or group | Within-snapshot identity or unique key |
|---|---|
| batches | snapshot primary key with ingestion timestamp |
| dim_security | security |
| fact_index_membership | security, index_id, effective, available_at |
| fact_financial_normalized | issuer, period, available_at |
| fact_price_daily | security, session, available_at |
| fact_macro_observation | series, observation, available_at |
| finnhub_daily / quote | security plus session / source_at, across batches |
| finnhub_profile / metrics | security plus retrieved_at, across batches |

marts applies available_at <= cutoff, keeps the newest known version and excludes expired membership. It checks coverage and staleness. These are query results, not persistent SQL views. pipeline.run replaces gold_current and keeps data/gold/<run>/metrics.parquet.

# 6   The decision ledgers

SQLite is a local transactional database. A transaction groups related writes so an interrupted assignment need not leave half a handoff. Two distinct files record different kinds of review.

## Figure 16   Operations SQLite relationships

![Operations SQLite relationships](diagrams/figure-16.png)

Read each row left to right. runs.id leads to Attempt time.  Why it matters  usage.run also refers to runs. The event and usage task fields are logical links.  Watch for  Assuming every logical link is a foreign key can hide orphaned evidence.

## Figure 17   Demo SQLite record

![Demo SQLite record](diagrams/figure-17.png)

Read each row left to right. TaskEnvelope leads to Envelope + result.  Why it matters  agents.review inserts JSON text once per primary task ID in tasks.sqlite.  Watch for  This one-table log cannot substitute for operations.sqlite.

ops/store.py lines 61–77 define runs(id, unique dedup), tasks(id, unique run and stage), events(id), usage(id), markers(name) and runtime(task, attempt). Parent identifies a prior task. The waiting index targets state and ready time. Runs carry evidence, review, artifact and its hash. A receipt describes consumption, not success.

Protect the database and artifacts together. Removing the ledger loses review context even if the final text survives.

# 6   Dates, units and retention

Stock variables such as assets are balances at a date. Flows such as revenue describe a span. Summing four balance sheets would inflate assets. S/public_data.py extracts facts using filing identity and tags, marks amendments and stores reconciliation breaks. company.trailing checks fiscal continuity before aggregating. The methodology specifies 80–119 days between adjacent ends and 350–380 across matched years. The synthetic finance.analyze instead requires 89–92 days and calendar quarter ends.

An additive year-to-date cash flow of 30 following 12 implies a quarter of 18. Subtraction requires the same vintage and definition. Earnings per share cannot be separated this way. A restated cumulative value can silently move expense between quarters if mixed with earlier filings.

Use raw USD in the private valuation path. The synthetic engine works in USD millions with shares in millions. There is no general multi-currency conversion layer in these paths.

## Table 6   Consequences of lost state

| Private location | What disappears | Recovery priority |
|---|---|---|
| data/bronze, public | Source bytes and manifests | Preserve before parsing again. |
| silver, catalog.duckdb | Typed tables and indexes | Reload only from intact permitted sources. |
| gold, outputs | Metrics, drafts and evidence manifests | Repeat identical settings and code if available. |
| expanded, inputs | Private coverage and licensed inputs | Restore original vintages. |
| reports, valuations | Dated research and assumptions | Preserve reviewed versions. |
| operations.sqlite | Assignments, costs and human decisions | Restore consistent backup. |
| models | Local inference assets | Reacquire approved version if excluded. |

No universal expiry policy was established. Content-addressed files can accumulate. Preserve old snapshots separately before replacing public assets. Restore drills should reconcile counts, hashes and approval state.

# 7   Who makes decisions?

Aegis uses the word agent for two different systems. One prints predetermined comments and runs checks. The other can ask a large language model (LLM) to select from approved actions. Orchestration is the management of that order of work. A role is an assignment with limited access, not a separate employee or necessarily a separate process.

## Figure 18   Investment firm analogy

![Investment firm analogy](diagrams/figure-18.png)

Read each row left to right. CIO leads to Challenge.  Why it matters  The analogy assigns accountability to research, challenge and controls.  Watch for  An organizational chart cannot demonstrate independent judgement.

## Figure 19   Actual execution

![Actual execution](diagrams/figure-19.png)

Read each row left to right. ops/cli.py leads to engine.worker.  Why it matters  The next assignment appears through a database transition. The roles do not chat directly.  Watch for  No worker means queued work remains idle.

Scale of agency   1 fixed sequence, 2 rules with branches, 3 model choice within bounds, 4 monitored replanning across goals, 5 independent continuous operation. The SDK design reaches 3 conditionally. The demonstrated fixture path reaches 2 at most. No live inference was exercised.

# 7   Mandates and evidence

Each row describes an assignment in ops/engine.py. The tools return selected fields of a frozen packet. Choosing a tool does not grant permission to browse a website or query arbitrary files.

## Table 7   Research mandates

| Role | Question or duty | Permitted context | Output |
|---|---|---|---|
| CIO | Choose specialist, revision, follow-up and paper stance. | packet, cited history | plan, reconsider, assess, decision |
| Data | Check fiscal period coverage and evidence gaps. | quality | data quality finding |
| Fundamentals | Assess durability of earnings and cash generation. | fundamentals, liquidity, valuation | analysis or revision |
| Quant | Test whether risk or valuation undermines the thesis. | valuation, price_risk, stress | specialist or revision |
| Macro | Explain sensitivity to the Treasury yield and discount rates. | rates, stress | specialist or revision |
| News | Review SEC current-report item codes. Do not infer undisclosed events. | filings | specialist or follow-up |

The CIO sees sector, fundamentals, period and trigger during planning. Plan.specialist allows Macro, Quant or News. Data checks quality and Fundamentals can request rates, filings or stress. The specialist answers the planned question. An SEC item code alone cannot prove the economic effect of an event.

Every SDK call consumes time even when inference is local. A hosted configuration also needs explicit spend controls. No provider bill or accepted production output was available.

# 7   Challenge and control

Each row describes an assignment in ops/engine.py. The tools return selected fields of a frozen packet. Choosing a tool does not grant permission to browse a website or query arbitrary files.

## Table 8   Control mandates

| Role | Question or duty | Permitted context | Output |
|---|---|---|---|
| Portfolio | Recommend a research priority for a diversified paper portfolio. Avoid sizing or trades. | valuation, price_risk | priority proposal |
| Challenge | Independently identify a downside or falsifier from your own evidence. A stress test is hypothetical, never an observed loss. | stress, liquidity, price_risk | independent challenge |
| Risk | Veto unacceptable losses or insufficient safeguards. Assess the bear sensitivity. | stress, price_risk | pass or veto |
| Compliance | Check the private draft mandate and required human gate. Veto violations. | controls | pass or veto |
| Audit | Verify source coverage, filing identity and reconciliation. Veto unsupported evidence. | audit | pass or veto |
| Reporting | Summarize the decision and the main caveat as a private research note. | fundamentals, valuation | private summary |

Challenge receives limited context to reduce anchoring. The CIO chooses Fundamentals, Quant or Macro for revision. Assessment can move on or request one of the allowed follow-ups. Portfolio proposes research priority. Risk, Audit and Compliance can veto. Reporting summarizes what survived the controls.

The same underlying model may serve several roles. Shared assumptions and common errors can persist through all three reviewers. A separate human should inspect source dates and contradictions before recording review.

# 7   What changes the plan

Take a hypothetical issuer with stable sales but exposed refinancing. The CIO can select Macro to examine rate sensitivity. A different plan selecting News routes the specialist assignment toward filing codes. Neither choice creates new network permission. The model expresses a choice and Python constructs the next task.

## Figure 20   Bounded decisions

![Bounded decisions](diagrams/figure-20.png)

Read each row left to right. Plan leads to Challenge.  Why it matters  Distinct evidence can reach the same independent checkpoint.  Watch for  A model may choose an irrelevant tool even when its response is well formed.

Control flow   perform loads history and evidence. choices limits available tools. selector builds an allowed response type. The SDK Runner uses max_turns=1 per call. A stage may require multiple calls. Repeated follow-up questions can produce a delegation_skipped event and move to Portfolio. invoke compares the tool output with the allowed value. claims checks support and records issues. Later stages can reuse the stored findings.

Concurrency   Asynchronous code can wait for a model while maintaining a lease. The worker's heartbeat protects an active assignment. Within a case the child generally follows a completed parent. Multiple cases can compete for eligible workers. This differs from twelve analysts all reasoning at once.

Memory   The packet, requested stage, parent, attempt, results and events persist locally. No cross-case learning system was established. A lost lease prevents stale completion. Examine failed tasks and reservations before any rerun.

> Next maturity step   Add evaluated recovery choices for missing or conflicting evidence. Test those choices against a fixed set of reviewed cases, cap retries and require an operator for new permissions. More roles alone would not raise autonomy.

# 7   Two ways to simulate a firm

In agents.py the five names describe ordinary Python. A directed acyclic graph (DAG) means work follows dependencies without looping back. The template text and risk tests are predetermined. A table of assignments can look like a conversation even when no model is loaded.

## Table 9   Offline roles and limits

| Role | Input and output | Decision limit |
|---|---|---|
| Analyst | Revenue and cash to a calculated statement | No interpretation beyond template |
| CIO | Fixed watch statement | No routing authority |
| Challenge | Bear value against close | No model debate |
| Risk | Breadth and cap arithmetic | Blocks infeasible universe |
| Audit | Claim IDs and batch ledger | Raises on invalid support |

agents.verify checks that the referenced evidence exists, its document hash matches the snapshot and the issuer belongs to the facts. A real citation can still be interpreted incorrectly. The targeted rejection test establishes a narrow control.

A different demo in S/offline.py submits IBM weekly to Scripted and runs the committee worker once. The expected destination is draft. This exercises the queue design with scripted replies. It cannot establish inference quality or cost.

Scheduled operations in ops/schedule.py compute periodic or filing triggers. The offline wrapper restricts workers and schedules to --once and rejects online options. A schedule definition does nothing after its process stops.

AGENT_INVENTORY.csv separates the twelve committee roles, five synthetic roles and supporting workflows. Treat the role status as conditional on installation, model configuration and a completed trace.

# 8   From statements to economics

A financial model connects observed numbers to assumptions. Aegis has three distinct ideas of value. One teaches discounting on synthetic data. Another projects operating cash flows using a capital structure. A committee shortcut capitalizes recent cash at an assumed hurdle. Always identify which one produced the number.

All Chapter 8 examples are hypothetical. Use consistent currency units throughout each example. A fraction of 0.04 is four percent. A change from 4% to 6% adds two percentage points.

## Figure 21   Dependencies of per-share value

![Dependencies of per-share value](diagrams/figure-21.png)

Read each row left to right. Sales leads to FCFF.  Why it matters  Free cash flow to the firm (FCFF) is cash available to all financing claims.  Watch for  Discounting an after-interest cash measure at a blended funding cost can count financing twice.

S/company.py trailing and S/valuation.py core

Take four quarters of sales 20, 25, 25, 30 against 90 last year. Trailing twelve months (TTM) sales are 100. Growth equals 100 / 90 − 1 = 11.11%. Quarter growth compares 30 with the corresponding prior quarter, say 24, giving 25%. A 13.89 point difference is a pace comparison, not an independent signal because the windows overlap.

Net income 8 divided by 100 gives 8% margin. Last year's 6% implies +2 points. Average assets of (75 + 85) / 2 = 80 give return on assets of 8 / 80 = 10%. Operating cash 13 less positive capital spending 4 gives free cash flow (FCF) 9. Cash conversion equals 9 / 8 = 112.5%. A working-capital release can temporarily lift this ratio. Avoid bank comparisons and flag incompatible income definitions.

# 8   Operating assets and funding

Read valuation.core, historical_beta and capital_cost in that order. The model book associates each result with inputs and a reason when it is unavailable. Check the applicability screen first. Financial, real estate and regulated businesses can require sector-specific logic.

Liquidity   Current assets 60 / current liabilities 40 = 1.5 times. The source field currentDebt is labelled current liabilities here. Verify its tag before substituting debt alone. Operator-supplied book debt 30 / equity 50 = 0.60. Debt / assets 100 = 0.30. A missing debt observation differs from explicit zero. Ledger.ratio blocks denominators at or below 1e−8.

Operating profitability   Earnings before interest and taxes (EBIT) 15 / sales 100 = 15%. With tax T = 20%, net operating profit after tax (NOPAT) = EBIT × (1 − T) = 12. Invested capital equals book equity + book debt − cash. Opening 60 and closing 70 imply average 65, so return on invested capital = 12 / 65 = 18.46%. Excess cash and lease treatment can distort this simplified definition.

Equity risk   Use paired adjusted simple returns, each price divided by its predecessor minus one. Beta = sample covariance of asset and benchmark / sample variance of benchmark. For 0.00024 / 0.00020, beta is 1.2. Zero variance provides no slope. market_window checks cutoff and exchange sessions. Thin histories and benchmark choice affect the estimate.

Capital asset pricing model   Cost of equity ke = risk-free rate rf + beta × equity risk premium. A 4% Treasury assumption and 5% supplied premium give 4% + 1.2 × 5% = 10%. Cost of debt kd uses a current borrowing yield or rf plus spread, for example 4% + 2% = 6%. A contractual coupon is not a current quote.

Weighted average cost of capital   WACC = [E × ke + D × kd × (1 − T) + P × kp] / (E + D + P). E, D and P are market values of common, debt and preferred. kp is the preferred cost. With 80 common, 20 debt and no preferred, (8 + 0.96) / 100 = 8.96%. This assumes stable financing and usable tax shields. A missing market debt value cannot safely be replaced with the latest balance-sheet line.

# 8   Discounted cash flow

Discounting asks how much future dollars are worth at a chosen annual required return. valuation.discounted uses supplied bear, base and bull assumptions. The following one-year illustration uses a rounded 10% rate for clarity.

1   Sales in year t equal prior sales × (1 + growth). Starting at 100 with 5% growth gives 105. At a 20% operating margin EBIT is 21. Apply 20% tax to obtain NOPAT of 16.80.

2   Reinvestment equals NOPAT × reinvestment rate. At 25% this consumes 4.20. FCFF = 16.80 − 4.20 = 12.60. Present value in year t = FCFF / (1 + WACC)^t. Year one contributes 11.45.

3   A growing perpetuity at horizon N uses last FCFF × (1 + g) / (WACC − g), where g is perpetual growth. At 2%, 12.60 × 1.02 / 0.08 = 160.65. Discount the terminal amount once, giving 146.05. Enterprise value (EV) totals 157.50. Terminal share is 146.05 / 157.50 = 92.7%.

4   Subtract market debt, preferred and minority claims, add back cash and other nonoperating assets. With net claims 25 and 10 diluted shares, the residual per share is (157.50 − 25) / 10 = 13.25. Check timing and dilution. The code blocks a nonpositive residual for per-share output.

Alternative exit   Year-one EBIT × supplied exit multiple of 8 gives 168 at exit. Discounting (12.60 + 168) / 1.10 gives 164.18. Treat these as alternative terminal assumptions. Adding both would double count the business.

> Sensitivity   valuation.sensitivity varies the base discount rate by ±1 point and terminal growth by ±0.5 points. At r = 11% and g = 2%, terminal value falls to 142.80. Require r above g. Large changes from small assumptions are a warning about precision.

The finance.dcf demo instead compounds starting FCF five years at −4%, 4% or 9%, discounts at 10% and uses 2% terminal growth. A flat 10 perpetuity with zero growth, cash 5, debt 20 and five shares yields (100 + 5 − 20) / 5 = 17 in test_golden. Its cash proxy depends on the fixture's simplified financing.

# 8   Relative and cash-based value

Comparable analysis asks how the market prices similar operating profit. valuation.multiples starts from a dated price and shares. Price 10 × 10 shares gives market equity 100. Add 20 of net claims for EV 120. Against sales 80 and EBIT 12, EV/sales = 1.5 and EV/EBIT = 10. Earnings of 8 imply price/earnings = 12.5. FCF of 5 implies price/FCF = 20.

For selected same-sector peers with eligible EV/EBIT ratios 8, 10 and 15, the median is 10. Apply it to target EBIT 12 to obtain implied EV 120. The code checks peer date within seven days and positive EV, and blocks nonpositive target EBIT for implied value. Selection remains subjective. Equal sector labels cannot ensure similar margins, leverage or reinvestment.

Committee shortcut   ops/evidence.py valuation uses recent FCF divided by cover shares for cash per share C. With FCF 100, 50 shares and a dated close P of 40, C = 2 and cash yield = 100 × C / P = 5%. Let y be the ten-year par yield in percentage points. At y = 4 the hurdle r = (y + 2) / 100 = 0.06.

## Table 10   Cash capitalization cases

| Case | Calculation | Hypothetical USD per share |
|---|---|---|
| Stress | 0.8 × 2 / 0.07 | 22.86 |
| Base | 2 / 0.06 | 33.33 |
| Upside | 1.1 × 2 / 0.05 | 44.00 |

These factors and two-point premium are custom assumptions. The shortcut does not model changing debt or reinvestment. Cover shares need not equal diluted shares. Missing price, nonpositive cash or absent shares prevent a usable comparison. JPM and experimental coverage have special restrictions.

Bond rows describe contractual coupons. A 5% fixed coupon on 1,000 face implies 50 annual interest before instrument-specific details. This illustrates the label only. No cash-flow-based yield-to-maturity calculation was established. Treat Tesla note groups separately from individual issues.

# 8   Price risk and prediction

forecast.py uses fixed orders. Let P be a raw close and x = 100 × ln(P). A move from 100 to 101 gives log change u of about 0.995. ARIMA(1,1,0) models the first difference of x using its previous difference. With coefficient 0.4 the next expected change is 0.398. The price median is 101 × exp(0.398 / 100) ≈ 101.40.

AR(2) uses two past returns. With coefficients 0.4 and −0.2 and returns 1 and 0.5, the forecast is 0.30. MA(1) uses the last surprise. A coefficient of 0.5 on an innovation of −0.6 gives −0.30. These are illustrative coefficients. statsmodels fits them without drift. Sum predicted changes before exponentiating. A 20-session simple average of prices totaling 2,040 is 102. A 50-session average uses 50 observations. These averages do not estimate the MA innovation.

For return models cumulative variance is innovation variance times the sum of squared cumulative impulse responses. With unit variance and cumulative responses 1 and 1.5, variance is 3.25. A Gaussian 95% log band uses approximately ±1.96 × sqrt(3.25) before transformation. Pointwise intervals omit parameter uncertainty and jumps.

Evaluation   Start with 100 ordered closes and fit through 70, 75, 80, 85, 90 and 95 observations. Each fifth-session error is absolute forecast minus actual in magnitude. Mean absolute error (MAE) for errors 1, 2, 1, 2, 1, 2 is 1.50. Compare the unchanged last close on exactly those dates. Count successful methods beating it strictly. Six terminal observations offer weak precision.

Risk   The committee uses sample log-return deviation × sqrt(252) × 100. Daily 0.01 gives 15.87%. finance.risk uses adjusted simple returns and sqrt(sessions). Momentum from 80 to 100 is 25%. Maximum drawdown takes the minimum of price / running peak − 1. A decline from 120 to 90 gives −25%.

> Check the series   Large absolute moves of at least 35% trigger rejection. Smaller splits or distributions can remain. Missing sessions and raw dividends can bias comparisons. Annualization assumes stable variance and little serial dependence.

# 8   Ranking and simulated fills

finance.score uses seven factor percentiles. Each is the average rank for ties divided by the number of companies. High margin, cash yield, stability, growth, momentum, bear gap and negative volatility help. Stability = 1 − debt/assets, so debt 30 and assets 100 imply 0.70. Bear value 80 against price 100 gives a bear gap of −20%. Lower volatility receives the higher rank after negation.

## Table 11   Profile weights in percent from contracts.Settings

| Factor | Institutional | Beginner | Aggressive |
|---|---|---|---|
| Margin | 25 | 30 | 15 |
| FCF yield | 25 | 15 | 15 |
| Stability | 15 | 25 | 10 |
| Growth | 15 | 15 | 25 |
| Momentum | 10 | 5 | 20 |
| Bear gap | 5 | 0 | 10 |
| Low volatility | 5 | 10 | 5 |

Score = 100 × sum of weight fractions times ranks. A top margin rank of 1 and all other ranks 0.6 give an institutional score of 100 × (0.25 + 0.75 × 0.6) = 70. This measures relative position. It has no calibrated probability meaning. Nonfinite factors or invalid weights raise errors. Growth and margin can share the same revenue noise.

paper requires sufficient names and feasible caps. Equal weights are 1 / count. A five-name portfolio would need 20% each, above every mandate. simulate separately allocates 100,000 equally, takes the next eligible open after the signal and charges 0.1%. At 50 per share a 20,000 budget fits floor(20000 / 50.05) = 399 shares plus 19.95 fees. This mechanical exercise ignores slippage and taxes.

No general portfolio optimizer, Monte Carlo engine, dividend attribution, Sharpe ranking or validated economic regime classifier was identified. A selected current universe creates survivorship bias. Future amendments and unvetted adjusted histories can leak later information even with a cutoff. Do not infer backtested returns from fixture timestamps.

# 9   From evidence to a stance

The operating note is a rule-based diagnosis. The committee can express a six-month paper opinion. The demo score is a separate ranking. There is no universal score threshold that buys a stock.

## Figure 22   Operating decision

![Operating decision](diagrams/figure-22.png)

Read each row left to right. Missing or late leads to Withhold.  Why it matters  For positive profit compare the signs of revenue growth and margin change.  Watch for  Scoring a missing quarter as zero would confuse ignorance with weakness.

## Table 12   Positive-profit operating branches

| Growth | Margin change | research.review result |
|---|---|---|
| Positive | Positive | Growth and margin expansion |
| Positive | Zero or below | Growth without margin expansion |
| Zero or below | Positive | Margin recovery only |
| Zero or below | Zero or below | Pressure on sales and margin |

A bullish price forecast cannot change these labels. finance.analyze assigns watch in the synthetic frame. The minimum breadth and individual caps are institutional 30 and 5%, beginner 20 and 5%, aggressive 15 and 8%. Risk blocks when any mandate fails the breadth test. All fail with five names.

These profiles are custom teaching choices. A higher aggressive score supplies no suitability analysis and grants no order authority.

# 9   When the committee abstains

ops/evidence.packet verifies the CIK, recomputes trailing values, examines accession formats and dates, reconciles FCF and checks approved source references. Vetoes add recency and risk constraints. Review the packet date independently from the date of the draft.

## Figure 23   Recommendation gate

![Recommendation gate](diagrams/figure-23.png)

Read each row left to right. Eligible packet leads to Paper stance.  Why it matters  A hard block overrides the requested stance in engine.perform.  Watch for  A clear gate can still admit a weak interpretation.

Cutoffs from ops/evidence.vetoes   Snapshot and yield at most 7 days old, quarter 155, cover shares 135, close 4. Future dates fail these recency checks. Drawdown below −35%, missing comparison or unavailable cash valuation can block. An experimental issuer or a later filing awaiting reconciliation also triggers a block.

Check the preceding 30 days for 8-K items 1.03, 4.02 or 3.01. Inspect the filing itself. A code is a request for investigation. Risk, Audit and Compliance can add vetoes. Citation and review issues can force a fallback artifact.

Allowed words include positive, neutral, negative, watch and insufficient evidence. Negative is an opinion about a covered case. Insufficient evidence can mean missing inputs or a policy veto, including a large loss. Preserve veto reasons so readers can distinguish them.

Replay deterministic calculations with identical snapshots, versions, settings and review clock. For model text preserve the original trace. A repeat call may differ. ops/cli.py approve passes the supplied run ID, artifact hash and current username to the store. This is a local review record, not independent identity attestation. No calibrated confidence probability, published rating or transaction follows automatically.

# 10   Outputs and their readers

A report is a dated derivative of a particular input bundle. There are nine practical output families below. Each family can contain multiple files. Only the packaged dashboard assets were counted as tracked presentation outputs here. Use Chapter 21 for operator commands.

## Figure 24   Reporting destinations

![Reporting destinations](diagrams/figure-24.png)

Read each row left to right. Gold frame leads to Draft folder.  Why it matters  The browser also exports CSV. The committee stores a separate artifact in SQLite.  Watch for  A demo filename can resemble real research. Inspect the manifest source.

## Table 13   Output register

| Family | Producer and source | Destination or access |
|---|---|---|
| Dashboard | public_data.export and bonds.build | R/docs JSON after manual promotion |
| CSV | R/docs/app.js displayed data | Browser downloads on request |
| Excel | report.workbook and quarterly | Synthetic Q1 draft folder |
| Word | report.report from frame and claims | Q1 outlook and security notes |
| Evidence | pipeline.run and simulate | JSONL, fills JSON, manifest |
| Research HTML | research.generate with optional CSV | Private data/reports via wrapper |
| Valuation JSON | valuation_cli.main | data/valuations by symbol and digest |
| Committee | engine and ops/report.py | Ledger draft and private console |
| OpenDocument | scripts/convert.sh and openoffice_export.py | Optional ODS and ODT copies |

# 10   How a draft becomes readable

The synthetic pipeline is closer to a month-end close than a mail merge. It locks the working data, enforces a March 31, 2025 cutoff, loads fixtures and derives a run key from package Python bytes, snapshot ID and serialized settings. The key uses 16 digest characters. A matching output is validated and reused. Dependencies outside the hashed files could still change results.

A temporary folder holds evidence.jsonl, research_claims.jsonl, SYNTHETIC_execution_test.json, ACI_Quarterly_2025_Q1.xlsx, ACI_Market_Intelligence_20250331.xlsx, ACI_Quarterly_Investment_Outlook_2025_Q1.docx and individual security documents. JSONL stores one structured record per line.

pipeline.py rereads the market workbook using openpyxl. It compares Universe_Screener cells with the frame using a floating tolerance of 1e−8, checks the dashboard for a chart and inspects the Word table for six rows. A manifest records file digests, synthetic provenance, draft status and blocked risk. The staged folder is renamed after validation.

> Boundary   These checks catch incomplete rendering. They do not establish that the accounting definitions are valid. A failed render can leave data/gold and tasks.sqlite even if a draft folder never appears.

For private HTML the generic research command and packaged research command have different roots. research.main uses outputs/research/<timestamp>/index.html. S/offline.py instead opens a new dated draft under the private data/reports folder. It can write a draft before reporting withheld forecasts. Check both the exit message and the note.

Optional conversion from A uses bash scripts/convert.sh <draft-folder> <new-output-folder> with Apache OpenOffice and its Python interpreter. This Linux helper opens Office files read-only, converts to ODS and ODT and inspects the result. Use a private destination. It is separate from the default batch.
In a separate development checkout, cli.py accepts aegis public-snapshot --manifest <path> --output outputs/public/snapshot.json and python -m aegis.bonds replays its reviewed cache. These are source-derived instructions requiring the original permitted cache. No public rebuild or automatic copy to the served directory was performed.

# 11   What happens in a browser

R/docs/index.html supplies the page structure. style.css controls layout and app.js loads data and builds tables, charts and navigation in the browser. The request for snapshot.json uses fetch with no-cache. This can revalidate a file with the server. It never causes the server to ask the SEC for new filings.

## Figure 25   Browser to data

![Browser to data](diagrams/figure-25.png)

Read each row left to right. Browser leads to app.js.  Why it matters  Selection changes the visible issuer without a database query.  Watch for  A missing snapshot breaks the main view. A missing bond file affects a separate panel.

Use the company search and sector filter to narrow issuers. Select a ticker, inspect Overview, then Financials. Compare annual and quarterly periods before exporting. The Treasury chart compares dates across tenors. The bond panel compares stated coupons. quote.html and quote.js support optional external embeds. TradingView, publisher and company links leave the saved evidence boundary.

Opening index.html via file may fail because browsers restrict local fetch. A loopback HTTP server supplies the files over a local address. A Pages deployment would serve a published copy remotely. None of these actions updates a frozen snapshot. Review and replace the intended assets, verify their dates and separately promote the site.

The private /draft route renders on request without prices. The library can check stored valuation filenames against their digests. The private library adds a server route at /market/ with an asset allowlist. ops/library.py modifies a specific JavaScript string to disable widgets. R/docs/app.js currently contains the target. A future rename could silently defeat that replacement. Test the private browser independently of Python's network controls.

# 12   Offline capability matrix

Offline has several meanings. Reading a saved file requires little more than a browser. Reproducing its creation requires the original inputs, program versions and permissions. Installing from scratch adds another dependency on matching package archives.

## Table 14   Offline capability matrix

| Component | Offline | Prior data | Installed needs | Credentials | Internet | Limit and check |
|---|---|---|---|---|---|---|
| Read JSON | Yes | Snapshot | Text reader | No | No | Inspect asOf |
| Serve static | Yes | R/docs | Python, browser | No | No | Select PFE |
| Excel, Word | Yes | Drafts | Viewer | No | No | Read manifest |
| Demo reports | Design | Fixtures | Full stack | No | No | Check draft hashes |
| Notes | Design | Snapshot | Full stack | No | No | Review dates |
| Forecast | Design | 100 closes | Model stack | Rights | No | Inspect folds |
| Console | Design | Assets | Full stack | Operator | No | health |
| Local LLM | Conditional | Weights | Model server | Config | No | Verify receipt |
| Hosted LLM | No | Packet | SDK | Key | Yes | Disabled |
| Refresh | No | Old cache only | Adapters | Varies | Yes | Inspect manifest |
| Install here | Blocked | No wheels | Python 3.12 | No | Kit needed | Count wheels |

Design means implemented but unverified here. Check means the suggested operator test. The static assets were parsed locally. Provider services, portal authentication and model execution were outside the run.

# 12   Why a fresh install stops

R/offline.py requires CPython 3.12 and creates .offline-env using local packages. A virtual environment isolates a project's installed libraries. A wheel is an installable Python package built for compatible systems. The ignored wheelhouse/requirements.txt in the Linux tree describes packages. No .whl files were present in that directory. The source tree lacks the wheelhouse entirely.

## Figure 26   Offline profile

![Offline profile](diagrams/figure-26.png)

Read each row left to right. Local kit [missing] leads to Saved snapshots.  Why it matters  Existing snapshots can outlive the runtime. Inference requires separate assets.  Watch for  A clean clone cannot install from a missing wheelhouse.

The launcher removes hosted keys and selected provider configuration, forces offline operation and disables automatic package downloads. network.py installs a process-level network guard. Browser links, other applications and a separately operated model server need their own controls.

The documented 2 GiB free space is release guidance, not a measurement on this machine. Add operating system space, environment, permitted archives, model files, temporary builds and a separate tested backup. The tracked 5.57 MB cannot estimate those needs.

If the computer shuts down, the console, workers and local model stop. Files survive normal shutdown. An independently configured remote website could keep serving a prior copy. No active remote schedule or current deployment was verified.

# 13   Git history and deployment

Git records local versions. GitHub can host a remote copy. Actions can run declared jobs and Pages can serve configured website files. These are separate services. main tracked origin/main at inspection. No fetch, push, portal inspection or active deployment took place.

History anchors   27e68ba describes separation of hosted credentials. 91b90e6 records earlier verification. e79bf60 adds reviewed bonds. 6df63a2 presents coupons and yield bars. de48708 packages the release under docs. Archive references in docs/Aegis-1.0.bundle include the earlier 6df63a2 tip. Archive history deserves its own disclosure review.

## Figure 27   Deployment sequence and break

![Deployment sequence and break](diagrams/figure-27.png)

Read each row left to right. Developer leads to GitHub [external].  Why it matters  R/.github/workflows/test.yml defines push and pull_request tests with read access.  Watch for  The workflow sits below docs and has no deployment step.

The nested job uses checkout, setup-uv, uv sync --locked, offline pytest and Ruff. It assumes the release is the root. No root .github/workflows file is tracked now. A successful historical run cannot establish a check on this revision.

The root Dockerfile expects /build/Aegis-GitHub/aegis-capital and /build/docs/snapshot.json. Both inputs moved. Containerization packages a process and dependencies into an image. It cannot correct a missing build path. Inspect R's own context separately before using Compose.

# 14   What the tests established

Fresh Windows run from A in the source release, Python 3.13.15. This is outside the declared 3.12 range. Plugin autoload, bytecode and pytest's cache were disabled. No application or test file was edited. Commands are also in TEST_COMMANDS.md.

## Figure 28   Quality checks

![Quality checks](diagrams/figure-28.png)

Read each row left to right. Synthetic fixtures leads to Six passes.  Why it matters  These are local contracts and arithmetic checks.  Watch for  They cannot verify remote truth, refresh rights or sustained operations.

The initial Linux-tree math and company selection stopped during collection because duckdb was unavailable. Math alone passed four cases in 2.23 s. In the identical source tree the math and agent selection collected six, passed five and failed one in 3.89 s because docx was missing. Appending the bundled library directory resolved that import. The same six then passed in 5.79 s with zero failures and zero skips. Do not add overlapping runs.

The Pydantic warning concerns AgentResult.model_id conflicting with a protected namespace. Resolve compatibility on the supported environment before relying on an upgrade. No financial assertion failed in the completed run.

test_math checks quarter conversion, perpetuity guard, drawdown, mandate limits, backtest restriction, fixture sales, rank bounds, trade timing, fees and cash limits. test_agents rejects unsupported claims and checks a formula-like sector remains a string in a temporary workbook.

STATUS.md reports prior Linux results of 142 passes with one error and 39 later targeted passes. Its 143-case conclusion spans runs. This review did not reproduce a full green suite.

# 14   Regression map

A unit test isolates one calculation. Integration tests exercise boundaries such as storage plus a worker. End-to-end checks should start at installation and finish with a readable artifact. Counts below are function definitions, before test parameter expansion.

## Table 15   Tests in A/tests

| Module | Count | Module | Count |
|---|---|---|---|
| test_agents | 2 | test_math | 4 |
| test_bonds | 3 | test_offline | 6 |
| test_committee | 11 | test_onboarding | 8 |
| test_company | 3 | test_operations | 6 |
| test_core | 1 | test_private_coverage | 3 |
| test_data | 4 | test_public | 8 |
| test_demo | 2 | test_reader | 2 |
| test_finnhub | 7 | test_research | 5 |
| test_forecast | 7 | test_valuation | 8 |
| test_infrastructure | 12 | test_web | 5 |

Group formula checks with valuation, forecast and math. Put company, bonds, public, data and Finnhub checks next to adapters. Use committee, onboarding, operations and coverage tests to examine state changes. Offline, web and infrastructure tests address the surrounding environment. scripts/check_bond_views.py targets a browser and requires extra tooling.

Ruff lint is configured in the nested job. No mandatory root type-check or automatic formatting gate was established. A library's data validation checks different properties from static type checking.

Most valuable missing evidence   A fresh checkout boot test on Windows, a complete rerun on a single supported build, independent reconciliation against permissioned raw filings, an authenticated restore rehearsal and a browser check of the exact publish set. No live tests were attempted.

# 15   Disclosure boundaries

A private label describes intended use. Files inherit actual exposure from their location, repository visibility, server rules and access permissions. This review writes only to docs-internal/infrastructure-review, outside both dashboard trees. The directory remains untracked and is not automatically private if later committed.

## Figure 29   Public and private material

![Public and private material](diagrams/figure-29.png)

Read each row left to right. R/docs leads to Frozen facts.  Why it matters  Operator artifacts belong outside the release.  Watch for  Sharing outer docs can include the source kits and Git bundle.

## Figure 30   Trust boundaries

![Trust boundaries](diagrams/figure-30.png)

Read each row left to right. Provider [external] leads to Local files.  Why it matters  ops/web.py checks operator credentials. S/offline.py binds to 127.0.0.1.  Watch for  Basic authentication on local HTTP does not protect a remotely exposed service.

# 15   Controls and residual risk

Most important finding   docs/OFFLINE.md calls the kit private while Git tracks a source distribution, a second release copy and a history bundle in docs/. The remote audience is unknown. Verify repository access, Pages source and uploaded artifact list before any further release. Inspect archive history privately. No public exposure is asserted.

The root .gitignore excludes root environment files, data, state, outputs and SQLite patterns. Anchored patterns do not cover every arbitrary nested directory. Ignore rules affect untracked paths. They cannot retract a previously committed object. Keep both credentials and draft artifacts outside this checkout.

The offline entry point prompts for a printable ASCII password. ops/web.py requires at least 32 trimmed characters and checks the operator identity. The local service disables access logs in the packaged launcher. Queue events, receipts and command output can still contain private evidence. Treat diagnostic exports as confidential.

> Scope of local screening   audit.py checks tracked text for selected long provider-token patterns and private key headers, reporting filenames only. No match surfaced in this pass. This does not clear binary bundles, all history, differently formatted secrets, ignored state or remote settings.

Dependency controls include a lock, restricted Python version and pinned Docker base. Rehearse upgrades in an isolated copy. Keep a dated license register for retained market files, backup permissions and model rights. Schedule a restore exercise, record the version and reconcile the run count.

Human review changes a local workflow state. It cannot grant a redistribution license. Keep source evidence, dated approvals and any release decision distinct.

# 16   Growth and cost scenarios

These are planning calculations, not throughput measurements. N is the number of companies. public_sources.endpoints creates 2N + 3 addresses for the current two-year curve design. A 0.55-second allowance per request estimates pacing alone. Additional policy checks, transfer, parsing and retries can dominate.

Assume 252 trading sessions per year and a hypothetical 100 bytes per daily row. Decimal MB = N × years × 252 × 100 / 1,000,000. These scenarios describe a possible price history. The dashboard does not contain that panel.

## Table 16   Illustrative load by universe

| Names | Requests | Pacing minutes | 10 years MB | 20 years MB |
|---|---|---|---|---|
| 10 | 23 | 0.21 | 2.52 | 5.04 |
| 100 | 203 | 1.86 | 25.20 | 50.40 |
| 500 | 1003 | 9.19 | 126.00 | 252.00 |
| 1000 | 2003 | 18.36 | 252.00 | 504.00 |
| 5000 | 10003 | 91.69 | 1260.00 | 2520.00 |

At 5,000 names the nominal 20-year panel is 25.2 million rows. Eight dense float64 columns alone take about 1.61 GB. Dates, strings, indexes, raw vintages, intermediate copies and reports add space. Compression can reduce disk use. This is not measured peak memory.

A full successful three-model experiment requires six historical fits and one final fit per method, or 21N fits. Time a single representative batch first. Compute time ≈ successful fits × measured seconds per fit plus failed attempts. Report time ≈ fixed setup + issuer count × measured render time. Neither coefficient was measured.

Hosted inference cost = input tokens × input tariff + output tokens × output tariff with consistent units. Add market licenses, hosting, disk and maintenance hours. No tariff, receipt total or hosting bill was supplied. Local limits in ops/limits.py set task, day and month budgets including 16,000 task tokens and zero local microdollars. Electricity and operator time remain real costs.

# 16   When the design should change

The first likely limit is authorized acquisition. Repeating a full request set can be wasteful even when the cache deduplicates identical bytes. Confirm whether a provider permits incremental pulls, then measure changed identifiers and time per successful refresh. A higher thread count does not increase a contractual allowance.

The next constraint is human reconciliation. If 2% of 500 issuers require intervention, ten reviews at a hypothetical fifteen minutes each consume 2.5 hours. At 5,000 issuers the same assumptions imply 25 hours. Measure the actual exception fraction before accepting a wider universe.

SQLite is a reasonable single-machine ledger for short transactions. WAL, or write-ahead logging, records changes separately before consolidation. It does not create unlimited concurrent writers. Track queue age, retries, database lock delays and abandoned leases. Move to a server database only when measured contention or multiple independent hosts justify the operational burden.

DuckDB fits analytical scans on local files. Project the columns actually used, split history into dated groups where useful and avoid materializing all company histories for a single symbol. Move compute off the workstation only if a measured batch misses the available window after local improvements.

> Decision rule   Expand after two comparable rehearsals finish inside an agreed window, preserve a verified recovery point and leave enough time for exceptions. Cost per reviewed issuer is more informative than cost per generated page.

No steady-state refresh interval or private storage growth could be measured without an operating history. For a capacity log capture record counts, elapsed times, peak memory, backup bytes and reconciled exceptions against each run ID.

# 17   Failure triage

Treat these as expected symptoms from the implementation. Confirm the first failing stage before taking recovery action. The final column is proposed.

## Figure 31   Recovery choices

![Recovery choices](diagrams/figure-31.png)

Read each row left to right. Failure leads to Last good copy.  Why it matters  A known good comparison separates input loss from a calculation defect.  Watch for  If integrity fails, restore to a new directory before replay.

## Table 17   Acquisition incidents

| Incident | Detection or safeguard | Recovery | Improve |
|---|---|---|---|
| Provider outage | Transport errors exhaust retries | Use dated cache. Resume after service recovery. | Track last success. |
| Expired key | Authorization error, no new observations | Replace via secure store. Check entitlement first. | Classify auth errors. |
| Response change | Parser error or missing fields | Preserve raw capture. Compare a prior fixture. | Version response contracts. |
| Access denied | robots or explicit denial stops retrieval | Suspend source. Seek permitted alternative. | Record review expiry. |
| Incomplete filing | Reconciliation flag or absent TTM | Check accession and units. Withhold comparison. | Track missing field reason. |
| Ticker change | CIK or symbol mismatch | Verify security identity and effective date. | Maintain dated aliases. |
| Delisting | Missing quotes or expired membership | Keep prior rows and document exit. | Add delisting cases. |
| Database locked | Busy error or stalled assignments | Stop competing writer. Check integrity on a copy. | Monitor lease age. |

# 17   Restoring a trustworthy state

Treat these as expected symptoms from the implementation. Confirm the first failing stage before taking recovery action. The final column is proposed.

## Table 18   Operational incidents

| Incident | Detection or safeguard | Recovery | Improve |
|---|---|---|---|
| Corrupt file | Digest or parsing failure | Quarantine copy. Recover trusted version. | Test manifests periodically. |
| Partial report | Validation error or absent final folder | Inspect stage and ledger. Replay intact inputs. | Check free space first. |
| Internet loss | Widgets or authorized refresh fail | Use stored reports and record cutoff. | Keep wheel kit locally. |
| GitHub outage | Cannot fetch or reach hosted copy | Stay on known commit and local snapshot. | Retain independent archive. |
| Dependency change | Import or regression failures | Restore locked environment in fresh location. | Test before promotion. |
| Computer loss | No local state or credentials | Recover kit and separate backup. Reissue secrets. | Exercise restore. |
| Invalid model | Schema, citation or veto event | Inspect trace. Hold draft and reconcile evidence. | Add adversarial fixtures. |

ops/store.py permits a retry when requested and attempt count is below three. A repeated structural failure needs investigation. ops/recovery.py checks the inventory and digests before promoting restored content. Confirm models separately with expected-models.json. Never treat an empty new ledger as a successful restore.

# 18   Pfizer from accession to note

The following numbers are from the local R/docs/snapshot.json, as of December 13, 2026 UTC. They were not checked against a live SEC filing. public_sources.ISSUERS identifies PFE on the selected list. The snapshot maps Pfizer to NYSE and CIK 0000078003. The latest quarter is September 27, 2026, Form 10-Q accession 0000078003-26-000127.

The designed collector requests listing, PFE-sub and PFE-facts and stores hashed gzip payloads under data/public. The checked-in result contains source references. No original raw replay was established. public_data.extract and periods organize the facts. company.trailing aligns them. These rows can be checked without creating a database.

## Table 19   Pfizer reconciliation in USD millions

| Period end | Sales | Profit | Free cash flow |
|---|---|---|---|
| 2025-12-31 | 17,557 | -1,648 | 4,503 |
| 2026-03-29 | 14,451 | 2,687 | 2,179 |
| 2026-06-28 | 15,034 | -248 | 302 |
| 2026-09-27 | 16,583 | 3,242 | 4,802 |
| TTM | 63,625 | 4,033 | 11,786 |

Net margin = 100 × 4,033 / 63,625 = 6.3387%. Reported TTM operating cash is 14,173 million, implying 2,387 million of eligible spending. TTM growth is +1.3379% while margin change is −9.31472 points. With positive income and lag false, research.review implies Growth without margin expansion. This is a branch trace, not a newly generated report.

A researcher should ask which charges drove the gap and check product mix, patent exposure and recurring expense. A sales increase alone cannot resolve that question.

# 18   Where the Pfizer trail ends

The public and private routes branch after the snapshot. A browser can display Pfizer immediately. The private reader can render the operating note from the same bytes. Neither step requires inserting Pfizer into the synthetic database.

## Figure 32   Pfizer sequence

![Pfizer sequence](diagrams/figure-32.png)

Read each row left to right. PFE + CIK leads to TTM snapshot.  Why it matters  The first row describes the inferred build. The latter rows follow available downstream inputs.  Watch for  No cached issuer close was established in these assets.

The cover count is 5,699,853,733 on October 28. Cash per cover share would be about 2.068 USD. The December 11 ten-year curve is 4.88%. Even though both quantities exist, ops/evidence.valuation returns unavailable without eligible price evidence. Do not present a hypothetical capitalization as an application result.

No actual PFE model trace, private approval, DuckDB load or weighted fixture score was established. ops/cli.submit defaults to no price. Its explicit price mode requires local inference. If submitted under the observed missing-price condition, the unavailable valuation is a veto. December 17 is six days after the curve and four after the snapshot. Recency checks must be rerun for the actual review date.

For an update, reconcile a new authorized manifest and period set, rebuild a candidate, compare the accession and trailing rows, then choose explicitly whether to promote the public copy. Regenerate private notes separately. A later review must retain its own packet and date.

# 19   Stabilization priorities

P0 means immediate critical intervention. P1 blocks dependable operations. P2 reduces material maintenance risk. P3 is optional. No confirmed active incident justified P0. Escalate promptly if unintended access is confirmed. Likelihood labels describe judgement or an observed condition, not measured incident rates.

## Table 20   First decisions

| Priority | Issue | Action | Days |
|---|---|---|---|
| P1 | Distribution scope | Review access and allowlist assets | 1–3 |
| P1 | Missing install kit | Recover compatible kit and test fresh | 2–5 |
| P1 | Root paths drifted | Choose one release root | 1–3 |
| P1 | Inactive root tests | Run tests against canonical tree | 1–2 |
| P1 | Uneven evidence | Track field completeness and review dates | 3–7 |
| P1 | Recovery not rehearsed here | Cold drill with hashed inventory | 1–3 |

Estimates are solo developer days of focused effort. Provider permission, hardware and review delays are excluded. The register includes dependencies and technical effects. These estimates can overlap, so do not sum them into a delivery commitment.

The biggest practical complexity is maintaining two release trees and three forms of valuation with different units. The 843-line valuation module and central ledger justify contract tests before extraction. Separate modules may be appropriate once their boundaries have evidence. Large files alone do not prove poor design.

No reliable attribution of AI authorship, comprehensive unused-code finding or proof of circular dependency freedom was obtained. Dynamic imports inside launcher branches complicate reachability. Do not remove a rarely called recovery path just because a simple import chart misses it.

Freeze additional agents, provider integrations and universe growth until the installation, backup and evidence checks work on one repeatable revision.

# 20   Current architecture

CURRENT STATE   The static site and private application share selected source assets inside release copies. Private execution also depends on an external home. A root archive layout and a project launch layout now coexist.

## Figure 33   Current system at this commit

![Current system at this commit](diagrams/figure-33.png)

Read each row left to right. Git root leads to Static assets.  Why it matters  A saved dashboard remains useful while installation is blocked.  Watch for  An operator following the top-level documentation can select the wrong directory.

Keep the deterministic calculation layer, dated snapshots, human gate and separate local state. Keep the distinction between source availability and financial interpretation. Preserve reproducible examples because they let a new maintainer diagnose a problem without consuming provider quota.

Simplify release packaging first. Preserve a read-only archive of existing versions, compare the two trees and choose one version-controlled source. Make reproducible packages build outputs. Replace implicit directory publishing with explicit selection. Remove stale entry instructions only after a tested equivalent exists.

The decision to add cloud infrastructure should follow a measured operational need. No design change was made during this review.

# 20   Proposed architecture

PLANNED   This design has no deployment status. It keeps one source, one private state boundary and an explicit review step before copying a small set of website assets.

## Figure 34   Proposed future state

![Proposed future state](diagrams/figure-34.png)

Read each row left to right. One source [plan] leads to Private home [plan].  Why it matters  Each release would include evidence of installation and restore.  Watch for  A broad copy rule could reintroduce private files.

## Table 21   Roadmap for one maintainer

| Phase and effort | Work and dependency | Benefit and risk | Acceptance |
|---|---|---|---|
| 1   Stabilize, 1–3 weeks | Recover kit, select root, check access, restore tests | Repeatable setup. Risk of archive loss. | Clean install and restore, no private site files. |
| 2   Improve, 3–6 weeks | After baseline add dated field checks, case replays and refresh manifests | Explain exceptions. Risk of false blocks. | Two repeatable refresh trials with matching source totals and veto logs. |
| 3   Scale, 4–10 weeks | After rights review benchmark larger cohorts and supervised replanning | Controlled growth. Risk of cost drift. | Measured budget and time targets met with recovery and human veto intact. |

The smallest useful next agent feature is a controlled request for missing evidence with an explicit stop condition. Evaluate it against known omissions before permitting additional actions.

# 21   Windows • locate and inspect

PowerShell commands below are read-only unless noted. Git and Python inspection were exercised in this workspace. The named launcher and installation procedures are source-checked instructions, unexecuted on a complete target installation. Open this folder in VS Code and use its PowerShell terminal.

    Set-Location "$HOME\OneDrive\Documents\GitHub\agentic_build"

    $repo = (git rev-parse --show-toplevel)

    git status -sb

    git rev-parse HEAD

    $release = Join-Path $repo 'docs\Aegis-1.0-source\Aegis-1.0'

    $project = Join-Path $release 'Aegis-GitHub\aegis-capital'

    Get-ChildItem $release

    python --version

    py -0p

Expect main at the cover hash for this report. py requires the Windows Python launcher. If unavailable, use the absolute path of a compatible 3.12 interpreter. Get-Command python shows which executable PowerShell selected. System Python here reported 3.13.15.

> Private material   git status should identify this untracked review. Avoid broad staging. Keep a separate private copy. If Git reports a different root or existing edits, inspect those differences before changing revisions.

For a future authorized connected update at the Git root, first preserve local work privately and confirm the upstream. These commands contact GitHub and the last one changes the checkout. They were not run.

    git fetch origin

    git log --oneline HEAD..origin/main

    git diff --stat HEAD origin/main

    git pull --ff-only

Proceed with the last command only for a reviewed fast-forward on a clean branch. A divergence error means stop and reconcile history. Recheck release paths and snapshot dates after updating.

# 21   Windows • serve or install

The static site needs no private package installation. From the previous PowerShell session use only the nested dashboard directory. This test server has no login. Bind to loopback, avoid optional external links and stop with Ctrl+C.

    Set-Location $release

    python -m http.server 8080 --bind 127.0.0.1 --directory .\docs

In a second terminal open http://127.0.0.1:8080/ and inspect PFE. If the port is busy, choose another local port in both places. A directory listing means check index.html and the working directory.

For a full installation obtain a separate trusted release with matching wheels outside any docs folder. The next path is an example for a native Windows kit, which was unavailable. A Linux manylinux kit requires a compatible Linux environment such as an existing WSL installation. Never use Linux wheels in native Windows.

    $kit = Join-Path $HOME 'Aegis-Private\Aegis-1.0'

    Set-Location -LiteralPath $kit -ErrorAction Stop

    Test-Path .\wheelhouse\requirements.txt

    Get-ChildItem .\wheelhouse\*.whl | Measure-Object

Stop if the list is empty or package hashes, Python version or platform do not match. Run install only in a fresh compatible kit. It creates .offline-env and uses isolated pip with no index. The launcher selects this environment automatically.

    py -3.12 -I .\offline.py install

    py -3.12 -I .\offline.py doctor

For development in a separate private source copy, the nested workflow uses uv sync --locked from A. uv is a dependency manager and may require network preparation. uv sync --locked --offline requires a complete cache. Neither operation was performed. Do not put a working private runtime in the public tree.

# 21   Windows • operate privately

Start in the separately installed kit directory. Use the same home and port settings in both terminals. The example chooses a folder outside the repository. Do not point a rehearsal at existing production state.

    $env:AEGIS_HOME = Join-Path $HOME '.aegis-offline'

    py -3.12 -I .\offline.py inventory

    py -3.12 -I .\offline.py start

Enter a unique printable operator password of at least 32 random ASCII characters at the prompt. Open http://127.0.0.1:3000/library as operator. Do not paste keys into shell history. Offline Stable clears hosted keys. A connected development profile requires separate approval and secure environment injection.

From a second kit terminal, check health and state. For a trace use an ID returned by history. These commands can display confidential text. Do not send output to public support logs.

    py -3.12 -I .\offline.py health

    py -3.12 -I .\offline.py status

    py -3.12 -I .\offline.py ops history

    $run = Read-Host 'Existing run ID'

    py -3.12 -I .\offline.py ops trace $run

    py -3.12 -I .\offline.py ops verify $run

    py -3.12 -I .\offline.py stop

Health checks reachability. Trace returns stored run details. Verification reconciles recorded handoffs. Stop requests shutdown, so confirm the first terminal exits. A fresh home may have no runs. Skip trace and verify when history is empty.

> Separate command   offline.py verify runs the packaged tests. offline.py ops verify requires a run ID. offline.py demo submits a scripted IBM example and changes the ledger. Use an isolated practice home for demos. No persistent workers or schedules are necessary to read a snapshot.

# 21   Windows • generate and open

From the installed kit with AEGIS_HOME set, the following commands write private artifacts. Use a fresh practice home and run one command at a time. They were verified against argument dispatch, without creating investment reports.

    py -3.12 -I .\offline.py reports

    py -3.12 -I .\offline.py research

    py -3.12 -I .\offline.py value --example --evaluate

    py -3.12 -I .\offline.py value PFE

reports creates or validates the synthetic Q1 set. research generates dated filing notes. Forecasts require appropriate prices. The example valuation is fictional. A PFE request can produce unavailable rows where assumptions or market history are missing. Examine the JSON before interpreting results.

    $h = $env:AEGIS_HOME

    Get-ChildItem "$h\outputs\draft\2025\Q1" -Recurse -File

    Get-ChildItem "$h\data\valuations" -File

    Get-ChildItem "$h\data\reports" -File

    $note = Get-ChildItem "$h\data\reports\*.html" |

        Sort-Object LastWriteTime -Descending | Select-Object -First 1

    if ($note) { Invoke-Item -LiteralPath $note.FullName }

Open the selected .xlsx or .docx in Explorer with Excel or Word. Read the adjacent manifest first. CSV exports open in a spreadsheet. Inspect identifiers as text to preserve leading zeros. View JSON in VS Code. A missing path can mean a different home or a stopped build.

If a report is withheld, preserve its error message and inspect the input dates before repeating. Do not use an approval command to bypass a missing price. If a local CSV is permitted, research --csv <file> --authorized is the explicit retention path. Replace the placeholder with an actual quoted path only after confirming rights.

# 21   Windows • recovery drill

From the kit directory stop the console and any independent writers. Verify the destination is a new directory on a protected independent volume. The example assumes E: exists and retention is permitted. Never overwrite a good backup.

    $dest = 'E:\PrivateAegis\cold-20261217'

    py -3.12 -I .\offline.py backup $dest --authorized

    Get-FileHash (Join-Path $dest 'inventory.json') -Algorithm SHA256

Store the printed inventory digest separately. Confirm ledger and file counts. The allowlist in ops/recovery.py includes selected data directories, inputs, outputs, the analytical catalog and demo task database. The operations ledger has a separate backup routine. Models are inventoried for later verification.

On a replacement machine prepare Python 3.12 and matching kit first. Validate the backup digest against the separately stored value. Restore into a new directory outside docs. Use the same kit working directory throughout.

    $new = Join-Path $HOME 'Aegis-Recovered'

    py -3.12 -I .\offline.py restore $dest $new

    $env:AEGIS_HOME = $new

    py -3.12 -I .\offline.py doctor

    py -3.12 -I .\offline.py ops history

    py -3.12 -I .\offline.py verify

Compare run IDs, inventories and one draft with the original. Inspect expected-models.json. Provision models, credentials and licensed inputs separately. Keep the original untouched until acceptance. An unsafe path, existing destination or changed digest should halt the drill.

For source-level regression in an already provisioned private development copy, start at A and use uv run --offline pytest -q tests/test_math.py. The targeted commands used for this review are documented separately. ModuleNotFoundError means check interpreter and dependencies before diagnosing the financial logic.

# 22   Learning path and exercises

Beginner   Read Chapters 1–4 and open the JSON in VS Code. Trace from what a reader sees to the path that supplies it. Intermediate   Read providers, warehouse, finance, report and the corresponding tests. Advanced   Follow one assignment through engine, claims, store and recovery. Work on a disposable copy. These exercises need no provider calls or changes to financial data.

## Beginner

1. Find the assessment revision.

2. Locate the usable home page.

3. Find Pfizer's identifier.

4. Count the yield rows.

5. Distinguish price and coupon.

6. Trace an operating margin.

## Intermediate

7. Reconcile Pfizer cash.

8. Locate a rank weight.

9. Find an abstention condition.

10. Inspect the demo key without opening a database.

11. Trace an Excel cell check.

12. Run one math check in a provisioned copy.

## Advanced

13. Follow a Macro choice.

14. Identify an idempotency key.

15. Predict a worker loss.

16. Find a leakage control.

17. Identify a release mismatch.

18. Design a restore assertion.

# 22   Answer key

1. git rev-parse HEAD at root should match the cover.

2. R/docs/index.html loads the nested assets.

3. snapshot.json gives 0000078003. Preserve zeros.

4. The rates array contains 486 dates.

5. bonds.json holds contractual rates. Optional price links leave the snapshot.

6. valuation.core divides trailing EBIT by trailing sales.

7. Four FCF entries sum to 11,786 million.

8. contracts.Settings gives Beginner margin 30%.

9. ops/evidence.vetoes rejects missing valuation.

10. warehouse.KEYS defines issuer, period and available_at for financials.

11. pipeline.run reloads Universe_Screener and compares with frame.

12. Use pytest tests/test_math.py::test_golden with offline settings.

13. Plan permits Macro. engine.perform dispatches after analysis.

14. tasks uses UNIQUE(run,stage) and runs uses unique dedup.

15. Inspect lease expiry and attempt handling in ops/store.py.

16. warehouse.marts applies available_at before selecting latest version.

17. The workflow is under R and absent at repository root.

18. Compare inventory digest and run count in a separate home.

A useful final exercise is to explain why a fresh report date, a recent filing date and a valid current market quote are three different checks. Each is controlled by a different stage.

# A   Questions the Owner of Aegis Should Be Able to Answer

## 1. What exactly have I built?

A local research suite with saved filings, a synthetic investment lab and optional model-assisted private review.

## 2. How much of this application actually works?

Both snapshots parse and six targeted tests pass. There is no defensible whole-system percentage.

## 3. How many lines of code am I responsible for maintaining?

15,147 physical non-test lines per release plus 3,012 test lines. Repeated copies need release discipline.

## 4. Which components are essential?

For reading, the dashboard files. For research, validated inputs, financial functions, private storage and a supported runtime.

## 5. Which components are unnecessarily complicated?

Duplicate trees and overlapping launch paths impose the clearest avoidable burden.

## 6. Where does the application actually run?

Browser code runs on the reader's machine. Python runs wherever launched. Models may require a separate server.

## 7. Where does the financial data physically reside?

The shared snapshots are in R/docs. Private databases ordinarily reside under AEGIS_HOME/data.

# A   Owner questions 8–14

## 8. What information is available to the public?

Dashboard assets are intended for public viewing. Actual site and repository visibility are unverified.

## 9. What information is private?

Logs, drafts, model receipts and licensed inputs are private by design. Check physical permissions.

## 10. What happens when I turn off my computer?

Local computations and serving stop. Previously saved files remain.

## 11. What continues running without my involvement?

Only independently hosted resources could continue. No active background service was established.

## 12. Are there actual AI agents making decisions?

A real SDK integration exists. No actual model decision was observed here.

## 13. What is the difference between my agents and ordinary scripts?

Committee roles can choose tools or follow-ups within fixed limits. Demo roles fill templates.

## 14. What happens when I run the entire pipeline?

There is no single universal run. The demo stores fixtures, calculates ranks, checks claims and stages documents.

# A   Owner questions 15–21

## 15. How do I know whether the financial information is accurate?

Reconcile units, accession and period to a permitted original. A matching hash alone proves no economic truth.

## 16. How do I know whether the financial models are correct?

Use independent examples, edge cases, golden tests and out-of-sample benchmarks. Review assumptions separately.

## 17. How do I know whether my reports contain current information?

Check snapshot, curve, filing, close and share dates individually against the decision date.

## 18. Can I trust the investment conclusions?

Use conclusions as review prompts. Predictive reliability and suitability were not established.

## 19. What would happen if Finnhub or another provider disappeared?

Private refresh and dependent prices could stop. Saved statements and synthetic arithmetic remain.

## 20. Can I run everything offline?

No. Cached and installed functions can run locally. Fresh acquisition and hosted inference need connectivity.

## 21. Can I rebuild the entire system from GitHub alone?

No. Missing packages, private state, rights, credentials and model files must be supplied separately.

# A   Owner questions 22–28

## 22. What information would I lose if my computer failed?

Unbacked drafts, private caches, assumptions, approvals and task receipts may disappear.

## 23. Am I respecting the access restrictions of external websites?

The code contains access controls. Current permissions and terms were not independently checked.

## 24. What does it currently cost to operate?

No metered calls were made for the review. The total operating bill is unknown.

## 25. What would it cost to expand coverage?

Use Chapter 16 request, row and fit counts plus actual provider tariffs and measured review hours.

## 26. What are the five most likely things to break?

Installation, stale inputs, provider schema, release paths and worker state are the first places to investigate.

## 27. What are the five most important improvements?

Review exposure, restore the kit, choose one root, reinstate regression checks and reconcile evidence.

## 28. Is the project overengineered?

The bounded committee is ambitious for one operator. Keep ordinary arithmetic independent of inference.

# A   Owner questions 29–35

## 29. Could I realistically maintain it myself?

Yes for bounded coverage with a tested kit and scheduled maintenance. Broad live coverage needs measurement first.

## 30. How would an experienced software engineer evaluate this project?

An engineer would value typed boundaries and question release reproducibility.

## 31. How would an experienced data engineer evaluate this project?

A data engineer would value version keys and ask for end-to-end raw lineage and historical constituents.

## 32. How would an experienced financial analyst evaluate this project?

An analyst would separate operating trends from illustrative valuations and ask for independent evidence.

## 33. What skills have I demonstrated by building this system?

The repository demonstrates Python integration, SQL modeling, financial reasoning, testing and reporting.

## 34. What are the biggest gaps in my current technical knowledge?

Personal proficiency cannot be inferred. Installation isolation, transaction recovery and publication scope merit assessment.

## 35. What should I learn next?

Practice a clean install, trace one field, simulate a veto and restore a private copy before adding providers.

# B   Documentation discrepancies

1. Root README.md points at Aegis-GitHub/aegis-capital and a dashboard under docs. The tracked project and index are inside R. The original links cannot establish current hosting.

2. docs/OFFLINE.md describes 70 wheels and release ZIPs. The Linux copy has an ignored requirements list and zero wheel payloads. docs/SHA256SUMS lists ZIP files absent from Git. An external distribution may differ.

3. A/STATUS.md discusses a release branch and earlier acceptance. The current branch is main. Those Linux results are historical. They cannot certify Windows.

4. R/.github/workflows/test.yml describes checks at a release root. This repository has no corresponding top-level workflow. Treat automated checks as inactive here.

5. Root Dockerfile references source and snapshots at their previous locations. Compare the selected build context before relying on Compose.

6. A/PLAN.md leaves foundation milestones open despite tested financial functions. Checklist status alone understates implementation. Conversely a marked orchestration milestone does not certify live operation.

7. Root README describes a public dashboard and separate private research. The kit and a history bundle now sit under the outer docs directory. Actual remote publication is unknown.

8. A/VALUATION.md assumes an original repository layout. valuation_cli.py rejects a working output path containing docs. Use the packaged private-home route or separate private checkout.

# B   Evidence standard and limits

Assessment date   December 17, 2026 in Colorado. A Git-tracked path is evidence of a local revision. It does not prove a remote deployment. The report uses these classifications for particular claims, never for every behavior of a file.

## Table 22   Classification guide

| Status | Meaning and example |
|---|---|
| VERIFIED WORKING | Observed locally. Cached record arithmetic and six targeted tests. |
| IMPLEMENTED BUT UNVERIFIED | Source present. Committee inference and full private recovery. |
| PARTIALLY IMPLEMENTED | Pieces present with a missing dependency. Offline distribution. |
| MOCK OR DEMONSTRATION | Intentionally synthetic or scripted. IBM committee and Q1 lab. |
| PLANNED | Recommendation or future intent. Allowlisted release pipeline. |
| DEPRECATED | Requires evidence of retirement. No formal retirement inferred from a broken path. |
| MISSING | Absent from inspected scope. Root workflow and wheel payload. |
| UNABLE TO VERIFY | Cannot decide here. Live Pages, provider rights, remote job history. |

FILES.csv indexes the full checkout at the assessed revision. SYSTEM_INVENTORY.csv maps package paths, imports, line numbers and checks. DATA_SOURCE_INVENTORY.csv distinguishes declared rights from observed access. AGENT_INVENTORY.csv separates roles and jobs. TECHNICAL_DEBT_REGISTER.csv contains priority and dependency judgments.

The inventory reads all tracked paths, compares duplicate release bytes, parses Python definitions and classifies non-code assets. Focused implementation review followed principal paths. This is neither a line-by-line semantic certification nor a full security audit. Private home contents, archives beyond listed references, live deployments, paid providers and historical bills were outside testing.

# C   Glossary • Software foundations

## Table 23   Definitions 1

| Term | Meaning |
|---|---|
| API | An agreement on how to ask a service for a result. |
| CLI | Command-line interface, such as the offline.py commands. |
| Runtime | The interpreter and libraries in which code executes. |
| Virtual environment | An isolated directory of installed Python packages. |
| Wheel | An installable Python archive for compatible platforms. |
| Lockfile | A recorded resolution of dependency versions. |
| Container | A packaged execution environment with process isolation. |
| Static website | Files served without generating each response from a database. |
| Loopback | An address on the same machine, such as 127.0.0.1. |
| HTTP | The request and response protocol used by the browser. |
| JSON | Text representing named fields, arrays and primitive values. |
| YAML | Indented configuration text used by workflows and Compose. |
| Serialization | Converting an object to a stored or transmitted representation. |
| Schema | Rules for field names, types and permitted values. |
| Primary key | The field or fields identifying one row. |
| Foreign key | A declared reference to a row in another table. |
| Grain | What one row means, such as one security on one date. |

# C   Glossary • Data and finance

## Table 24   Definitions 2

| Term | Meaning |
|---|---|
| SQLite | A local SQL engine used for transactional task records. |
| DuckDB | An embedded analytical SQL engine used for batches and facts. |
| Parquet | A column-oriented file format for typed analytical data. |
| Data lake | A collection of files in varied formats. Bronze is a small analogy. |
| Warehouse | Organized historical data prepared for consistent analysis. |
| ETL and ELT | Extract then transform before load, or load first and transform later. |
| Lineage | The path from source observation through calculations to output. |
| Point in time | Information available by a specified decision cutoff. |
| CIK | SEC identifier for a reporting entity. |
| Accession | Identifier for a particular regulatory submission. |
| XBRL | Tagged financial facts, with units and periods. |
| TTM | Trailing twelve months, often four adjacent quarters. |
| FCFF | Cash after operating tax and reinvestment available to all capital. |
| Beta | Estimated sensitivity of returns to a benchmark. |
| WACC | Market-weighted required return across financing claims. |
| Drawdown | Decline from a previous high. |
| Walk-forward | Estimate on earlier data and evaluate on subsequent dates. |

# C   Glossary • Operations and agency

## Table 25   Definitions 3

| Term | Meaning |
|---|---|
| Idempotency | Repeating an operation without duplicating its intended effect. |
| Lease | Temporary authority to work on a task. |
| Transaction | Writes that succeed or fail as one unit. |
| Cache | A stored copy for reuse under freshness and rights conditions. |
| Rate limiting | Restricting request frequency or consumption. |
| Orchestration | Choosing and sequencing dependent work. |
| DAG | A directed dependency graph without cycles. |
| Asynchronous execution | Allowing other work while an operation waits. |
| LLM | A language model that generates text or structured responses. |
| Agentic workflow | A process delegating some bounded choices to a model. |
| Dependency injection | Passing a collaborator, such as Scripted, into a worker. |
| Observability | Ability to infer execution state from traces and records. |
| CI/CD | Automated integration checks and delivery or deployment steps. |
| ORM | Object-relational mapping, an alternative to the direct SQL used here. |
| Digest | A compact fingerprint of bytes for later comparison. |
| Veto | A rule or reviewer decision preventing a positive clearance. |
| SDK | A library for integrating a service into an application. |