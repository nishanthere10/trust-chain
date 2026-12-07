@echo off
echo Starting Docket Server on Port 5050...
cd docket\server
uv run trustchain serve --host 127.0.0.1 --port 5050
pause
