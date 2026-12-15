# Aegis Capital Intelligence development rules

Read [MASTER_SPEC.md](MASTER_SPEC.md), [PLAN.md](PLAN.md) and [STATUS.md](STATUS.md) for project constraints and current work. Inspect only files relevant to the assignment.

## Scope and resource use

- Stay within the authorized objective. Get approval before expanding scope. Only refactor across the repository when explicitly requested. Preserve working functionality and unrelated edits.
- Reuse existing architecture, schemas, functions and adapters whenever practical. Avoid unnecessary dependencies and duplicate documentation.
- Keep calculations deterministic and fixtures synthetic and clearly labeled. Prefer deterministic Python over repeated LLM calls for routine tasks.
- Cache reusable external data and intermediate results within source permissions. Check input versions, configuration and freshness before reuse. Skip rebuilding unchanged datasets and artifacts.
- Change strategy before retrying a failed approach. After two failed attempts on the same blocker, record both attempts, the blocker and what would unblock it in STATUS.md. Stop that portion and continue only independent work in scope.

## Safety and evidence

- Keep external actions disabled by default. Never incur paid external API or hosted model charges without explicit authorization. Do not activate persistent workers, schedulers or trading functionality without authorization. Preserve the research-only restriction on live orders.
- Never expose credentials, private research reports or proprietary data through GitHub Pages. Keep them out of the repository's public `docs/` tree and anything it serves. Never commit secrets.
- Never fabricate financial data, citations, model outputs or test results.

## Verification and handoff

- After each code slice, run targeted tests with `uv run --offline pytest -q <test-path>`. When appropriate, run the full offline regression suite once at completion with `uv run --offline pytest -q`. For documentation-only edits, verify the diff and links.
- Update STATUS.md at milestones and completion with verified results and limitations. Distinguish implemented, tested and deployed work with evidence for each. Flag experimental and incomplete functionality explicitly.
- Include verification and handoff in the acceptance criteria. Stop immediately once the criteria are satisfied.

## Sprint convention

Use these fields in the assignment and its existing handoff. Link to details already recorded elsewhere.

| Field | What to record |
| --- | --- |
| Assignment objective | One outcome and its scope |
| Files affected | Expected paths at kickoff and actual changes at completion |
| Acceptance criteria | Observable conditions for completion |
| Testing requirements | Checks, commands, outcomes and reasons for skips |
| Known limitations | Gaps, blockers and any required next step |
| Completion summary | Criteria met, evidence and delivery status |
