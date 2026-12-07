@echo off
echo.
echo ================================================================
echo LAUNCHING DOCKET SERVER ON PORT 8010
echo ================================================================
echo.
echo Server URL: http://127.0.0.1:8010
echo.
echo Opening browser in 3 seconds...
echo Press Ctrl+C to stop the server when done
echo.

cd /d "%~dp0docket\server"

REM Open browser after 3 seconds
start /B cmd /c "timeout /t 3 /nobreak >nul & start http://127.0.0.1:8010"

REM Start server on port 8010
uv run trustchain serve --host 127.0.0.1 --port 8010
