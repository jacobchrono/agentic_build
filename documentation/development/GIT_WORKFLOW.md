# Git workflow for one maintainer

Use main in the existing checkout. A repository stores snapshots and history. The working directory holds editable files. Git tracks paths already in the index (staging area). Untracked files are local until staged. Ignore rules hide selected untracked files from normal status. They cannot remove previously committed content.

## Daily PowerShell routine

Use the existing Aegis checkout. Check that the root is the approved project, the branch is `main` and origin points to `jacobchrono/agentic_build`. Inspect remote settings privately. Preserve all user changes. Record HEAD for recovery. Stop for unexpected worktrees, another writer, divergence or conflicting edits. The final two commands require a clean checkout and authorization to contact GitHub and update main.

    git rev-parse --show-toplevel
    git branch --show-current
    git rev-parse HEAD
    git worktree list

    git status -sb
    git fetch origin
    git merge --ff-only origin/main

A remote is another repository. Origin names the configured GitHub remote. Fetch updates local knowledge of remote commits. Pull combines fetch and integration. A branch points to a commit. A fast-forward moves that pointer along existing history. A merge joins histories. Rebase recreates commits on another base. Never rewrite shared history. A worktree is an extra checkout sharing the repository. Use only the existing main checkout. No new branches, worktrees, detached development, duplicate checkouts or pull requests. Any exception requires Jacob's explicit approval for the specific task. A Windows lock cannot coordinate cloud tasks. Follow the sequential handoff below.

After editing, follow [testing](TESTING.md). Example for a README change from the root with the installed virtual environment.

    .\.venv\Scripts\python.exe scripts/check_repository.py
    .\.venv\Scripts\python.exe scripts/check_docs.py
    git add -- README.md
    git diff --cached --check
    git diff --cached
    git commit -m "Clarify setup instructions"
    git status -sb

A commit records staged content locally. Select individual files and inspect the diff in Desktop before Commit to main. The checker reads local Git status, index sizes, common sensitive paths and release size without fetching. It cannot certify file contents or inspect every prior commit. Investigate warnings at 10 and 50 MiB. Keep generated files out even when small.

## GitHub synchronization

Jacob alone publishes. Follow [owner review and synchronization](DEVELOPMENT_ENVIRONMENT.md) and check the [Pages impact](../website/WEBSITE_MAINTENANCE.md) before any push. Automated jobs must never publish. The Windows checkout is reserved for operation, authorized integration, recovery and verification.

## Structure, releases and recovery

Keep application code in src, regression fixtures in tests, procedures in documentation and tools in scripts. Only docs is for the public site. Keep internal reviews, runtime state, databases, recovery bundles and generated release archives private. A tag identifies a specific commit. A GitHub Release can attach separately reviewed downloads to a tag. See [release preparation](RELEASES.md). Git LFS stores pointers with separate object hosting. Regenerate dependencies from the lock instead.

A stash temporarily stores changes and normally omits untracked files. It cannot replace a backup. Before major integration, use a fresh destination outside the checkout and copy private files, uncommitted work and ignored evidence separately. Use [runtime backup](../operations/BACKUP_AND_RECOVERY.md) for application state.

    $dest = Join-Path $HOME ("AegisRecovery-" + [guid]::NewGuid())
    New-Item -ItemType Directory -Path $dest
    git bundle create "$dest/all.bundle" --all
    git bundle verify "$dest/all.bundle"
    git bundle list-heads "$dest/all.bundle" refs/heads/main

Compare the listed main revision with the recorded commit. Inspect history in place with `git log` and `git show`. For a separately authorized replacement computer, restore into an unused folder on that machine with `git clone -b main "$dest/all.bundle" "$dest/restore"` and check `git -C "$dest/restore" fsck --full`. The recovered origin points to the bundle. Verify HEAD before reconnecting to GitHub. Follow [installation](../getting-started/INSTALLATION.md).
