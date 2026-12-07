@echo off
echo.
echo ================================================================
echo LAUNCHING RBI CHATBOT (Dependencies Fixed)
echo ================================================================
echo.
echo Chatbot URL: http://127.0.0.1:8090
echo Docket Server: http://127.0.0.1:8010
echo.
echo Opening browser in 3 seconds...
echo.

cd /d "%~dp0test-applications\rbi-compliance-chatbot"

set TRUSTCHAIN_TRACE_URL=http://127.0.0.1:8010
set TRUSTCHAIN_HMAC_KEY=demo-key-replace-in-production

REM Open browser after 3 seconds
start /B cmd /c "timeout /t 3 /nobreak >nul & start http://127.0.0.1:8090"

echo Starting chatbot (this will take a few seconds)...
echo.
uv run uvicorn chatbot.main:app --host 127.0.0.1 --port 8090
