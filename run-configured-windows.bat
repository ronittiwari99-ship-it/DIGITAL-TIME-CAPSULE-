@echo off
cd /d "%~dp0"
where py >nul 2>nul
if errorlevel 1 (
  python configure_and_run.py
) else (
  py -3 configure_and_run.py
)
pause
