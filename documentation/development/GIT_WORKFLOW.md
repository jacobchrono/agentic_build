# Git workflow for one maintainer

Use main in the existing checkout. A repository stores snapshots and history. The working directory holds editable files. Git tracks paths already in the index (staging area). Untracked files are local until staged. Ignore rules hide selected untracked files from normal status. They cannot remove previously committed content.

## Daily PowerShell routine

In GitHub Desktop select the repository and main, inspect Changes and use Fetch origin. Pull only with a clean working directory and no divergence. Use PowerShell for the fast-forward guarantee.

    git status -sb
    git fetch origin
    git merge --ff-only origin/main

A remote is another repository. Origin names the configured GitHub remote. Fetch updates local knowledge of remote commits. Pull combines fetch and integration. A branch points to a commit. A fast-forward moves that pointer along existing history. A merge joins histories. Rebase recreates commits on another base. Never rewrite shared history. A worktree is an extra checkout sharing the repository. Reserve temporary branches and worktrees for specific isolation needs and integrate tested work promptly.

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

Push transfers commits. Only after explicit approval for publication and the potential [Pages rebuild](../website/WEBSITE_MAINTENANCE.md), review all outgoing commits and the nine-file site.

    git log --oneline origin/main..main
    git diff --stat origin/main..main
    .\.venv\Scripts\python.exe scripts/check_site.py
    git push --dry-run origin main:main
    git push origin main:main
    git fetch origin
    git rev-list --left-right --count main...origin/main

Expect two zeros. Desktop calls this Push origin. A dry run cannot guarantee server acceptance. On rejection retain the exact error privately. Check authentication, remote, divergence and unpublished objects before changing anything. Never force a push. If the checkout shows unexpected copies under docs, stop publication and compare with the reviewed site manifest.

## Structure, releases and recovery

Keep application code in src, regression fixtures in tests, procedures in documentation and tools in scripts. Only docs is for the public site. Keep internal reviews, runtime state, databases, recovery bundles and generated release archives private. A tag identifies a specific commit. A GitHub Release can attach separately reviewed downloads to a tag. See [release preparation](RELEASES.md). Git LFS stores pointers with separate object hosting. Regenerate dependencies from the lock instead.

A stash temporarily stores changes and normally omits untracked files. It cannot replace a backup. Before major integration, use a fresh destination outside the checkout and copy private files, uncommitted work and ignored evidence separately. Use [runtime backup](../operations/BACKUP_AND_RECOVERY.md) for application state.

    $dest = Join-Path $HOME ("AegisRecovery-" + [guid]::NewGuid())
    New-Item -ItemType Directory -Path $dest
    git bundle create "$dest/all.bundle" --all
    git bundle verify "$dest/all.bundle"
    git clone -b main "$dest/all.bundle" "$dest/restore"
    git -C "$dest/restore" fsck --full

A restored clone points to the bundle. Verify the recovered revision before reconnecting a remote. To inspect a previous version use git log and git show, then git switch --detach with the selected hash in the recovery clone only. Recreate the environment using [installation](../getting-started/INSTALLATION.md). Keep active Git metadata outside cloud synchronization if files reappear. For a separately approved move, clone into a fresh local folder, verify refs, transfer private state independently, test, then add the new checkout to Desktop. Retain the original.
