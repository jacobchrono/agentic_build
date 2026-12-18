# Install on Windows

Use a standard user account with a local writable folder and enough space for a separate private backup. Prefer a short path outside synced folders. Use Git, PowerShell, CPython 3.12 with venv and uv. VS Code is optional. Get installers through trusted channels on a connected machine. Both project and lock restrict the application to 3.12. A system Python that can show the website may still be incompatible with the application.

Open the project folder in VS Code and choose Terminal → New Terminal → PowerShell. From the checkout root check the tools.

```powershell
git rev-parse --show-toplevel
git status --short --branch
Get-Command uv
uv --version
uv python find --offline 3.12
```

If Python is absent, install CPython 3.12 first or explicitly authorize a connected `uv python install 3.12`. Use uv 0.9.26 for consistency with the container and CI. If the lock format is rejected, stop and check tool compatibility. Keep the original lock.

## Check existing storage before initialization

```powershell
Get-ChildItem Env: | Where-Object Name -Like 'AEGIS_*' | Select-Object Name
Get-Item .\data,.\outputs,.\state,"$HOME\.aegis-offline" -ErrorAction SilentlyContinue
```

If an earlier operator used another path, disk or container, locate and back it up first. For an existing custom home set `$env:AEGIS_HOME` to its absolute parent of `data` in each terminal. Keep it on a private, access-controlled local volume, outside the project. A conflicting `AEGIS_STATE` must be reconciled before running. Never guess a new location for an existing warehouse. For a replacement PC follow [recovery](../operations/BACKUP_AND_RECOVERY.md) before doctor.

## Connected development install

```powershell
uv sync --locked --python 3.12
uv pip check
.\.venv\Scripts\python.exe -V
.\aegis.ps1 help
.\aegis.ps1 inventory
```

Expect a root `.venv`, compatible dependencies, Python 3.12.x and JSON coverage. Sync installs the editable project and dev tools, and can change the environment. It needs package network access on a cold cache. No provider key or inference required. Choose the same interpreter in VS Code. Keep this checkout with its sibling public assets. A standalone Python wheel omits the dashboard. Use [normal operation](../operations/OPERATING_MANUAL.md) after setup. No daily sync, activation, WSL or Docker is required.

## Optional environments

On Linux or WSL use a separate Linux checkout and environment, `umask 077` and an owner-only home. Run the same uv sync, then `.venv/bin/python -I offline.py inventory`. In an extracted Linux kit use `sh ./aegis inventory` with python3.12 installed. Avoid sharing a live database across OSes.

Docker provides a separate Operations Center with a named volume under `/state`. It cannot see your native home automatically. Inspect existing volumes with `docker volume ls` before use. Only for a deliberate separate installation, with Docker running, a private `AEGIS_OPS_TOKEN` supplied securely and authorization for image/package downloads, run `docker compose config --quiet` then `docker compose up --build ops`. Use port 3000. Stop with Ctrl+C and `docker compose stop ops`. Never remove the data volume. Keep inference and scheduled profiles off. Native backup does not cover this volume. Image builds and volume restoration remain unverified.

For a disconnected machine follow [offline setup](OFFLINE_SETUP.md). If scripts are blocked by local policy, use `.\.venv\Scripts\python.exe -I -X utf8 offline.py doctor` and substitute other actions directly. Use `verify` for tests. Avoid system-wide policy changes.
