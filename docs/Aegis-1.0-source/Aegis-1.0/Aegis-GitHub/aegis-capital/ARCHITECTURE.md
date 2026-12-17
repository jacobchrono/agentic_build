# Aegis architecture

## Boundaries verified in the repository audit

The original CLI calls pipeline.py, which locks the DuckDB writer, versions its Parquet and synthetic evidence, calls agents.review and validates draft Excel and Word files. That deterministic mode has no inference credentials and remains isolated. The independent public snapshot builder uses checksum-verified SEC and Treasury inputs. Pages serves repository-root docs only. The optional TradingView panels render external content on demand.

The private research command reads a reviewed snapshot, checks authorized prices against exchange sessions and fits three models in Python. Google News RSS retrieval is disabled. The parser remains available for authorized stored records. Neither headlines nor third-party widget data enter the inference context. Private data, queue files, approvals and outputs must stay outside docs and Git.

## Durable state

SQLite WAL lives on a single persistent local disk. BEGIN IMMEDIATE serializes short queue claims and budget checks. Model calls run outside transactions. Task IDs, attempt tokens and expiring leases prevent late workers from committing. Task results and child handoffs commit together. A failed model call with uncertain billing retains the reservation. The same database enforces run limits and task, UTC day and UTC month allowances for cost, tokens, tool calls and attempt time. Persistent controls guard new work, schedules, dispatch and paid reservations. Events contain observable results and receipts only.

## Research committee

Each SDK call creates a role-specific Agent and invokes Runner with structured Pydantic output, one turn and tracing disabled. Analyst tool selection uses a constrained model output. The runtime validates it against that role's permissions before calling a read-only SDK FunctionTool. Roles with one permitted evidence view receive that view directly. Structured outputs pass through a durable handoff queue. The CIO chooses the specialist and the revision delegate. Policy requires a challenge and revision before risk, audit and compliance reviews. Deterministic blocks override model stances. The reporter rechecks evidence hashes before generating a private structured artifact. This is a bounded workflow, not an unconstrained trading agent.

Real input data and model opinions remain separate. Model reasoning is not recorded. Observable prompts, validated outputs, tools, dependencies, errors, timing, receipts and vetoes are inspectable. The runtime has no publishing or execution tool.

By default the scheduler submits once per UTC key on weekdays after 22:00, Saturday after 12:00, and on the first day of each calendar quarter after 12:00. All windows are configurable. Optional SEC watches poll every 15 minutes by default. A separately authorized weekday quote job uses the private Finnhub warehouse. Initial discovery establishes an accession baseline. A newly observed 10-Q, 10-K, 8-K or amendment triggers an independent job. Unreconciled new filings block approval. A file lock admits a single scheduler per state directory. Refresh the dated financial snapshot separately.

## Observability

The visible private console refreshes every 15 seconds. Authenticated GET /api/status reads a consistent operations snapshot. It verifies evidence and artifact digests on each detail load, re-evaluates current review blockers, and renders stored tasks and parent links. An empty database renders an empty state. The trace endpoint includes original unverified responses even if commentary is withheld from the committee panel. Only the CLI can submit or sign a draft. See [DEPLOYMENT.md](DEPLOYMENT.md) for deployment and recovery.

In committee-3 and committee-4 the CIO chooses a material question for the requested mandate, routes the specialist and reviser, then assesses whether the revised work resolves the challenge. It can proceed or commission one additional evidence check by Data, Macro, News, Quant or Fundamentals. Portfolio and the final CIO receive any further findings. The mandatory independent review stages have no bypass. Audit and Compliance see the revised and portfolio proposals without each other's judgments. The underlying model can be shared across roles, so judgments can be correlated.


Committee-4 adds field-level citations to existing tool receipts. The initial challenger receives no analyst conclusions or delegation text. The reviser sees the original, challenge and validation findings. A repeated question or rebuttal suppresses optional follow-up. When the analyst requests the already scheduled specialist, that task retrieves the requested view once. The private draft retains earlier disagreements and the evidence delta. Replay verifies the blind input, role model, research record and existing approval gates. See [worker configuration and limitations](OPERATIONS.md#independent-research-and-review).

## Offline release

The [offline launcher](../../OFFLINE.md) loads the existing source tree with a private working directory. The same authenticated FastAPI app serves the research library, the existing operations views and allowlisted dashboard files. The private app disables widgets and third-party frames. The local socket guard is installed on package import before providers load. The [source register](src/aegis/source_policy.csv) feeds both the warehouse and the demo workbook. The [recovery guide](../../OFFLINE.md#cold-backup-restoration-and-emergency-stop) covers the ledger and full private file inventory.
