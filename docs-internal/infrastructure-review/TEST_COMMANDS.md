# Targeted offline checks • December 17, 2026

Run in a disposable PowerShell session from the Git root. Commands assume the same machine and installed packages. The test modules create temporary synthetic files via pytest. No collection of live financial data is involved.

~~~powershell
$repo = git rev-parse --show-toplevel
$env:PYTHONPATH='src'
$env:AEGIS_NETWORK='offline'
$env:PYTEST_DISABLE_PLUGIN_AUTOLOAD='1'
Set-Location "$repo/docs/Aegis-1.0-linux-x86_64/Aegis-1.0/Aegis-GitHub/aegis-capital"
python -B -m pytest -p no:cacheprovider -q tests/test_math.py tests/test_company.py
python -B -m pytest -p no:cacheprovider -q tests/test_math.py
python -B -m pytest -p no:cacheprovider -q tests/test_company.py
Set-Location "$repo/docs/Aegis-1.0-source/Aegis-1.0/Aegis-GitHub/aegis-capital"
python -B -m pytest -p no:cacheprovider -q tests/test_math.py tests/test_agents.py
$py=(Get-ChildItem "$HOME/.cache/codex-runtimes/*/dependencies/python/python.exe" | Select-Object -First 1).FullName
python -B -c "import sys,pytest;sys.path.append(r'$([IO.Path]::GetDirectoryName($py))\Lib\site-packages');sys.exit(pytest.main(['-p','no:cacheprovider','-q','tests/test_math.py','tests/test_agents.py']))"
~~~

The combined first selection stopped at collection after 9.83 s. The separate company attempt confirmed missing duckdb. The number successfully collected before interruption was not captured. Math alone passed 4 of 4 in 2.23 s. In the source release, 5 of 6 passed in 3.89 s before adding the document library. The final selection passed 6 of 6 in 5.79 s with no skips, one protected namespace warning and no assertion failures. System Python 3.13.15 is outside the supported range. The temporary library fallback is specific to this diagnostic. For operations use the locked 3.12 environment.

The other tests were not counted as skipped. They were outside the executed selection. Historical Linux results appear separately in Chapter 14.
