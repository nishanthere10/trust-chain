@echo off
echo.
echo ================================================================
echo LAUNCHING RBI COMPLIANCE CHATBOT (Test Application)
echo ================================================================
echo.
echo This demonstrates Docket tracing with a real RAG application
echo.
echo Chatbot URL: http://127.0.0.1:8090
echo Docket Server: http://127.0.0.1:5050 (must be running)
echo.
echo Opening browser in 3 seconds...
echo Press Ctrl+C to stop the chatbot when done
echo.

cd /d "%~dp0test-applications\rbi-compliance-chatbot"

REM Set environment variables
set TRUSTCHAIN_TRACE_URL=http://127.0.0.1:5050
set TRUSTCHAIN_HMAC_KEY=demo-key-replace-in-production

REM Open browser after 3 seconds
start /B cmd /c "timeout /t 3 /nobreak >nul & start http://127.0.0.1:8090"

REM Start chatbot on port 8090
echo Starting chatbot...
echo.
uv run uvicorn chatbot.main:app --host 127.0.0.1 --port 8090
