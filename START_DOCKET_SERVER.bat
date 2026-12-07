@echo off
echo ========================================
echo   Starting Docket Server
echo ========================================
echo.
echo This will start the full Docket server with:
echo   - Trace Workbench UI
echo   - Agent Runs viewer
echo   - Calibration dashboard
echo   - MCP server
echo.
echo Server will be available at:
echo   http://127.0.0.1:8000
echo.
echo Press Ctrl+C to stop the server
echo ========================================
echo.

cd docket\server
uv run trustchain serve --host 127.0.0.1 --port 8000

pause
