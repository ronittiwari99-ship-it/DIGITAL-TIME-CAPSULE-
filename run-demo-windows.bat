@echo off
setlocal
cd /d "%~dp0"
set "CAPSULE_DATABASE_URL="
set "CAPSULE_HOST=127.0.0.1"
set "PORT=8001"
set "CAPSULE_HTTPS="
set "VERCEL="
set "CAPSULE_SMTP_HOST="
set "CAPSULE_SMTP_FROM="
set "CAPSULE_EMAIL_AUTOSEND="
set "CAPSULE_OPENAI_API_KEY="
where py >nul 2>&1
if %errorlevel%==0 (
  py -3 --version >nul 2>&1
  if not errorlevel 1 (
    start "SnapTask - Keep this window open" cmd /k "py -3 server.py"
    goto open
  )
)
where python >nul 2>&1
if errorlevel 1 (
  echo Python 3.10 or newer is required. Install it from python.org and try again.
  pause
  exit /b 1
)
start "SnapTask - Keep this window open" cmd /k "python server.py"
:open
timeout /t 2 /nobreak >nul
start "" http://127.0.0.1:8001
