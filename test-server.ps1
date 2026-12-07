# Quick server test - starts server for 10 seconds then stops
Write-Host "Testing Docket Server..." -ForegroundColor Cyan
Write-Host ""

$serverPath = "C:\Users\kirti\Downloads\trustchain-agent-context-pack\trustchain-agent-context-pack\docket\server"

Write-Host "Starting server..." -ForegroundColor Yellow
$job = Start-Job -ScriptBlock {
    Set-Location "C:\Users\kirti\Downloads\trustchain-agent-context-pack\trustchain-agent-context-pack\docket\server"
    uv run trustchain serve --host 127.0.0.1 --port 8000 2>&1
}

Write-Host "Waiting for server to start (5 seconds)..." -ForegroundColor Yellow
Start-Sleep -Seconds 5

Write-Host ""
Write-Host "Testing connection..." -ForegroundColor Yellow

try {
    $response = Invoke-WebRequest -Uri "http://127.0.0.1:8000/" -TimeoutSec 5 -UseBasicParsing
    Write-Host "SUCCESS! Server is responding" -ForegroundColor Green
    Write-Host "Status: $($response.StatusCode)" -ForegroundColor Green
    Write-Host "Content length: $($response.Content.Length) bytes" -ForegroundColor Green
    
    # Check for our updated title
    if ($response.Content -match "Agents That Audit Themselves") {
        Write-Host "VERIFIED: Landing page has updated title!" -ForegroundColor Green
    } else {
        Write-Host "WARNING: Title not found (may be served from cache)" -ForegroundColor Yellow
    }
    
    Write-Host ""
    Write-Host "Server is working! Open: http://127.0.0.1:8000" -ForegroundColor Cyan
    
} catch {
    Write-Host "ERROR: Could not connect to server" -ForegroundColor Red
    Write-Host $_.Exception.Message -ForegroundColor Red
    
    Write-Host ""
    Write-Host "Server output:" -ForegroundColor Yellow
    Receive-Job -Job $job | Select-Object -First 20
}

Write-Host ""
Write-Host "Stopping test server..." -ForegroundColor Yellow
Stop-Job -Job $job
Remove-Job -Job $job

Write-Host ""
Write-Host "Test complete. To start server for real, run:" -ForegroundColor Cyan
Write-Host "  .\START_HERE.bat" -ForegroundColor White
Write-Host "or:" -ForegroundColor Cyan
Write-Host "  .\start-server.ps1" -ForegroundColor White
