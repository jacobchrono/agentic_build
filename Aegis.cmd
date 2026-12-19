@echo off
setlocal
if /I "%~1"=="lab" (
  if exist "%~dp0.venv\Scripts\python.exe" (
    "%~dp0.venv\Scripts\python.exe" -I -B "%~dp0offline.py" %*
  ) else (
    py -3.12 -I -B "%~dp0offline.py" %*
  )
  exit /b
)
if "%~1"=="" (
  echo Aegis Offline Stable - enter the operator password when asked.
  set "ACTION=start"
) else (
  set "ACTION=%*"
)
if exist "%~dp0wheelhouse\*manylinux*.whl" (
  wsl.exe --cd "%~dp0." -- sh ./aegis %ACTION%
) else (
  py -3.12 -I "%~dp0offline.py" %ACTION%
)
if errorlevel 1 pause
