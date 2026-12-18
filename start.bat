@echo off
setlocal
cd /d "%~dp0"

title Classic AI Launcher

if not exist "backend\.venv\Scripts\python.exe" (
    echo [ERROR] Missing backend\.venv\Scripts\python.exe
    echo Run these commands first:
    echo   python -m venv backend\.venv
    echo   backend\.venv\Scripts\python.exe -m pip install -r backend\requirements.txt
    pause
    exit /b 1
)

if not exist "frontend\node_modules" (
    echo [ERROR] Missing frontend\node_modules
    echo Run "npm install" inside the frontend folder first.
    pause
    exit /b 1
)

if not exist ".env" (
    echo [WARN] Missing .env. uedu mode requires UEDU_API_KEY.
    echo        Run: copy .env.example .env and set your API key.
)

echo Starting backend (FastAPI, port 8000, profile=uedu)...
start "Backend (FastAPI :8000)" cmd /k "backend\.venv\Scripts\python.exe backend\run_server.py --profile uedu"

echo Starting frontend (Next.js, port 3000)...
start "Frontend (Next.js :3000)" cmd /k "cd /d frontend && npm run dev"

echo Waiting for frontend (up to ~2 minutes)...
powershell -NoProfile -Command "for ($i = 0; $i -lt 60; $i++) { try { $c = New-Object System.Net.Sockets.TcpClient; $c.Connect('127.0.0.1', 3000); $c.Close(); exit 0 } catch { Start-Sleep -Seconds 2 } }; exit 1"

if errorlevel 1 (
    echo [INFO] Frontend wait timed out. Opening browser anyway; refresh later if needed.
)

start "" "http://127.0.0.1:3000"
echo Browser opened: http://127.0.0.1:3000
endlocal