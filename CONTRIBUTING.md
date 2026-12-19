# Development workflow

Jacob alone pushes. Use the [environment guide](documentation/development/DEVELOPMENT_ENVIRONMENT.md) before accepting cloud work. Local commits here are for authorized integration.

Follow [AGENTS.md](AGENTS.md). Use only the existing `main` checkout. Commit reviewed changes locally on `main`. Do not create branches, worktrees, additional checkouts or pull requests. Any exception requires explicit approval from Jacob for that task.

For financial changes preserve the [warehouse contract](documentation/data/FINANCIAL_WAREHOUSE.md), compare source hashes and test missing values, revisions and cutoff behavior offline.

Read [development rules](AGENTS.md) and the [architecture](documentation/architecture/SYSTEM_ARCHITECTURE.md). Use the [main checkout](documentation/development/GIT_WORKFLOW.md) and [locked editable install](documentation/getting-started/INSTALLATION.md). Reproduce the issue with a synthetic test and isolate private storage. Change the smallest relevant module. Preserve public hashes unless the content review explicitly covers the change.

Edit dependencies in [pyproject.toml](pyproject.toml) only when the existing stack cannot meet the need. With authorized package access update the lock with `uv lock`, inspect version and platform changes, then sync and test. Keep both files together. Run [verification](documentation/development/TESTING.md), `git diff --check` and `git diff --cached --stat`. Inspect staged data manually. Update the owning guide, release list and change log. Record limitations before requesting review. Never include personal state or publish as part of testing.
