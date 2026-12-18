# Disconnected installation and use

An installed environment can read saved statements, rates and bonds, perform deterministic calculations and produce local drafts without downloading data. The website preview only needs a recent Python with the standard library. Fresh data, hosted models and web links require connectivity. A local model still needs its own authorized files and running server.

For a new computer first obtain a [reviewed kit](../development/RELEASES.md) built for its operating system, architecture and CPython 3.12. Bring the interpreter installer with venv and pip separately. The old Linux requirements list contains no wheel payload. A source archive alone is insufficient.

1. Compare the ZIP hash with a trusted separately saved receipt using `Get-FileHash -Algorithm SHA256 .\kit.zip` from its containing directory. Stop on mismatch. Extract trusted files to a new folder.
2. Open PowerShell at the extracted root. Keep it separate from any development environment. Verify Python and inspect the manifest. The commands below make a new `.offline-env` from local, hashed binary packages and check dependency consistency. No network, credentials or paid services.
3. Run inventory before initialization. Restore existing private storage per [recovery](../operations/BACKUP_AND_RECOVERY.md). On a new machine use doctor, then follow the [manual](../operations/OPERATING_MANUAL.md).

```powershell
py -3.12 -V
Get-ChildItem .\wheelhouse\*.whl | Measure-Object
py -3.12 -I -X utf8 offline.py install
.\aegis.ps1 inventory
.\aegis.ps1 test
```

If the Windows Python launcher cannot find your interpreter, substitute the full path to a trusted CPython 3.12 executable, for example `& $python312 -I -X utf8 offline.py install` after setting `$python312`. Keep this executable installed because the virtual environment depends on its base interpreter.

Use `python3.12 -I offline.py install` and `sh ./aegis verify` on Linux. Windows `Aegis.cmd` remains a legacy kit shortcut, including WSL dispatch for manylinux kits. Prefer native PowerShell. A hash mismatch, missing distribution or partial installation calls for a rebuilt kit and fresh extraction. Do not reuse half-installed environments or bypass hashes. The Windows x64 kit was installed from 72 local wheels on CPython 3.12.14 in a fresh temporary extraction. A second physical computer and Linux remain unverified.
