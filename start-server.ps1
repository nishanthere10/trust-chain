# Start Docket Server
# Run this script to launch the server and open your browser

Write-Host "============================================================" -ForegroundColor Cyan
Write-Host "Starting Docket Server" -ForegroundColor Cyan
Write-Host "============================================================" -ForegroundColor Cyan
Write-Host ""

$serverPath = "C:\Users\kirti\Downloads\trustchain-agent-context-pack\trustchain-agent-context-pack\docket\server"

Write-Host "Server path: $serverPath" -ForegroundColor Yellow
Write-Host "URL: http://127.0.0.1:8000" -ForegroundColor Yellow
Write-Host ""

# Change to server directory
Set-Location $serverPath

# Start server
Write-Host "Starting server..." -ForegroundColor Green
Write-Host ""
Write-Host "Press Ctrl+C to stop the server" -ForegroundColor Yellow
Write-Host ""

# Wait 3 seconds then open browser
Start-Job -ScriptBlock {
    Start-Sleep -Seconds 3
    Start-Process "http://127.0.0.1:8000"
} | Out-Null

# Run server (blocking - will show logs)
uv run trustchain serve --host 127.0.0.1 --port 8000
