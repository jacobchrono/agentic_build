# Development environments

| Location | Role | Status |
| --- | --- | --- |
| University of Montana, agentic_build | Single Windows main checkout for operation, authorized integration, recovery and testing | Operational |
| jacobchrono/agentic_build on GitHub | Published main history | Jacob controls publication |
| Private Codex cloud | Only allowed target for scheduled development | Blocked pending verification |

Do not develop in older copies, create branches, extra worktrees or duplicate clones, or fall back to a local job. Keep private research on Windows. See [Windows operation](../operations/OPERATING_MANUAL.md) and [fictional lab](../DEMO.md).

## Owner review and synchronization

1. In GitHub Desktop select agentic_build. Use Repository → Show in Explorer to confirm the University of Montana folder. If absent, add the existing local repository. Select main. Stop if the folder, origin or branch is unexpected.
2. From the repository root in PowerShell run the following. Fetch requires network access. Compare HEAD with the integration receipt. Review Changes and every outgoing commit in History. Check for private files, large files, unexpected site assets and [publication effects](../website/WEBSITE_MAINTENANCE.md).

       git status -sb
       git rev-parse HEAD
       git fetch origin
       git rev-list --left-right --count main...origin/main
       git log --oneline origin/main..main
       git diff --stat origin/main..main
       .\.venv\Scripts\python.exe scripts/check_site.py

3. The first count is local-only commits, the second remote-only. If the second is nonzero, stop and compare both histories. Preserve changes and use the [Git guide](GIT_WORKFLOW.md). Never force-push. If both are zero, nothing needs publishing.
4. Only Jacob selects **Push origin** after reviewing a clean main with no incoming commits. Fetch again. Expect two zeros and identical output from `git rev-parse HEAD` and `git rev-parse origin/main`. Check the same commit on GitHub. This does not confirm cloud synchronization.

## Cloud admission and return

Keep all scheduled jobs paused until one private environment and a private return path have been proven. Record the environment ID, selected repository, approved SHA, cost limits, permissions and platform privately. Do not grant publication rights. Reject automatic branches, worktrees or pull requests. Do not assume local files, local locks, authentication or previous cloud sessions are available.

1. Obtain a fresh owner receipt for a clean, synchronized main and no pending edits, returns or competing assignments. Verify the same SHA in the cloud before every task. Without independent local visibility require a new owner confirmation for each run.
2. Review the exact proposed source list. Limit it to needed package files, tests, reviewed scripts, configuration, lock and public instructions. Do not send history bundles, environments, secrets, private data, logs or internal reports. Require explicit rights review for snapshots. If required assets are missing, report blocked tests. Supply the full reviewed technical assignment separately as private input and verify readability.
3. In an approved Linux environment with CPython 3.12 and uv 0.9.26, from the source root use `uv sync --locked --python 3.12` only with approved package access. Use native dependencies. Set `AEGIS_NETWORK=offline` and `PYTEST_DISABLE_PLUGIN_AUTOLOAD=1` in the task environment. Set AEGIS_HOME to a unique temporary folder and leave AEGIS_STATE unset. Run `uv pip check --offline` and the [verification commands](TESTING.md). Require a synthetic dry run before scheduling. Windows launchers need separate Windows checks.
4. Authorize one assignment at a time. Keep the next job paused until the previous return has been integrated, verified and synchronized. Require Phase 2 contracts, tests and outstanding issues before Phase 3. If the scheduler cannot enforce this, use manually authorized sequential cloud runs only.
5. Require a private patch including new files, base SHA, file list, test log and limitations. Inspect the patch contents and paths before local use. On matching clean main run `git apply --check $patch` with the reviewed file path in $patch. After authorization use `git apply $patch`, test, inspect the diff and follow [local commit review](GIT_WORKFLOW.md). Never push from automation.

If interrupted, freeze subsequent jobs. Preserve the last patch and receipt privately, compare its base to current main and check for partial application. Recover unfinished work through the original task if available. Never replay a patch blindly or assume workspace persistence. Repeat owner verification before resuming.
