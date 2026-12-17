@echo off
setlocal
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
