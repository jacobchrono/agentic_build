# Aegis development rules

Use the existing main checkout for routine work. Inspect status and preserve all user changes. Explain any specific recovery or isolation need before using a temporary branch or worktree. Integrate validated work promptly when authorized. Follow the [Git workflow](documentation/development/GIT_WORKFLOW.md). Update documentation, test, inspect the staged diff and commit only intended files locally. Never rewrite shared history or force-push. Require explicit current-task authorization for remote publication, pushes and deployments.

Maintain a single-operator, research-only investment analysis tool. Preserve user work. Inspect Git status, affected paths and private state before changes.

- Use one [src package](src/aegis/cli.py), root project and lock, tests and scripts. No release copies in development or the site. Use uv with CPython 3.12. Reuse dependencies and avoid unnecessary refactoring.
- [README](README.md) is the entry point. Update the [authoritative guide](documentation/README.md) with every command or procedure change. Keep historical instructions labeled. Do not add competing manuals.
- Keep `docs/` within the [public allowlist](documentation/website/WEBSITE_MAINTENANCE.md). Never commit credentials, private datasets, model files, environments, caches, traces, financial drafts, generated reports or internal reviews. Verify licensing, retention and point-in-time provenance.
- Keep deterministic calculations and synthetic fixtures explicit. Document and regression-test any change to formulas, weights, thresholds, evidence gates or mandates. Never manufacture financial facts or test results.
- Default to offline. Never auto-enable paid services, hosted inference, workers, schedules, publication or trading. Preserve budget limits, source controls, independent verification and human review. Describe scripted demonstrations accurately.
- Back up before state changes. Never overwrite populated recovery destinations or discard history. Use isolated temporary stores for tests.
- From root run `uv run --offline --locked pytest -q` with the affected path after a code change. Complete [verification](documentation/development/TESTING.md) before handoff. Report blockers and distinguish local evidence from deployment. Track milestones in the change log or private task record.
