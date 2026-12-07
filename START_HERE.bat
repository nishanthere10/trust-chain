@echo off
echo ============================================================
echo Starting Docket Server
echo ============================================================
echo.
echo Server URL: http://127.0.0.1:8000
echo.
echo Press Ctrl+C to stop the server
echo.

cd /d "%~dp0docket\server"

REM Open browser after 3 seconds
start /B cmd /c "timeout /t 3 /nobreak >nul & start http://127.0.0.1:8000"

REM Start server
uv run trustchain serve --host 127.0.0.1 --port 8000

pause
