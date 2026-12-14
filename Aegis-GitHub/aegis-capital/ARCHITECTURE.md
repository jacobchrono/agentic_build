# Aegis architecture

## Boundaries verified in the repository audit

The original CLI calls pipeline.py, which locks the DuckDB writer, versions its Parquet and synthetic evidence, calls agents.review and validates draft Excel and Word files. That deterministic mode has no inference credentials and remains isolated. The independent public snapshot builder uses checksum-verified SEC and Treasury inputs. Pages serves repository-root docs only. The optional TradingView panels render external content on demand.

The private research command reads a reviewed snapshot, checks authorized prices against exchange sessions and fits three models in Python. Google News RSS is an optional personal feed reader. Neither headlines nor third-party widget data enter the inference context. Private data, queue files, approvals and outputs must stay outside docs and Git.

## Durable state

SQLite WAL lives on a single persistent local disk. BEGIN IMMEDIATE serializes short queue claims and budget checks. Model calls run outside transactions. Task IDs, attempt tokens and expiring leases prevent late workers from committing. Task results and child handoffs commit together. A failed model call with uncertain billing retains the reservation. Budgets count microdollars against the run and UTC calendar month. Events contain observable results and receipts only.
