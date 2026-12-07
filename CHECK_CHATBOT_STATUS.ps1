# Check RBI Chatbot Status

Write-Host "============================================================" -ForegroundColor Cyan
Write-Host "RBI CHATBOT STATUS CHECK" -ForegroundColor Cyan
Write-Host "============================================================" -ForegroundColor Cyan
Write-Host ""

# Test if chatbot is running
Write-Host "1. Testing chatbot connection..." -ForegroundColor Yellow
try {
    $response = Invoke-WebRequest -Uri "http://127.0.0.1:8090/" -TimeoutSec 2 -UseBasicParsing -ErrorAction Stop
    Write-Host "   SUCCESS - Chatbot is running!" -ForegroundColor Green
    Write-Host "   URL: http://127.0.0.1:8090" -ForegroundColor Cyan
    Write-Host ""
    Write-Host "   You can now:" -ForegroundColor White
    Write-Host "   1. Open http://127.0.0.1:8090 in your browser" -ForegroundColor White
    Write-Host "   2. Ask: 'What are the permitted contact hours?'" -ForegroundColor White
    Write-Host "   3. View trace at http://127.0.0.1:8010/traces" -ForegroundColor White
    exit 0
} catch {
    Write-Host "   FAILED - Chatbot is not responding" -ForegroundColor Red
    Write-Host "   Error: $($_.Exception.Message)" -ForegroundColor Yellow
}

Write-Host ""
Write-Host "2. Checking for running processes..." -ForegroundColor Yellow

$uvicorn = Get-Process -Name "uvicorn" -ErrorAction SilentlyContinue
$python = Get-Process -Name "python" -ErrorAction SilentlyContinue | Where-Object { $_.CommandLine -like "*8090*" }
$uv = Get-Process -Name "uv" -ErrorAction SilentlyContinue

if ($uvicorn) {
    Write-Host "   Found uvicorn process (PID: $($uvicorn.Id))" -ForegroundColor Green
} elseif ($python) {
    Write-Host "   Found python process (PID: $($python.Id))" -ForegroundColor Green
} elseif ($uv) {
    Write-Host "   Found uv process (PID: $($uv.Id)) - may be installing deps" -ForegroundColor Yellow
} else {
    Write-Host "   No chatbot process found" -ForegroundColor Red
}

Write-Host ""
Write-Host "3. Recommendation:" -ForegroundColor Cyan
Write-Host ""

if ($uv -and !$uvicorn) {
    Write-Host "   The chatbot is likely installing dependencies (first run)." -ForegroundColor Yellow
    Write-Host "   This can take 1-2 minutes." -ForegroundColor Yellow
    Write-Host ""
    Write-Host "   Check the command window for progress." -ForegroundColor White
    Write-Host "   Wait for: 'INFO:     Uvicorn running on http://127.0.0.1:8090'" -ForegroundColor White
} elseif (!$uv -and !$uvicorn) {
    Write-Host "   The chatbot failed to start." -ForegroundColor Red
    Write-Host ""
    Write-Host "   Try running manually:" -ForegroundColor White
    Write-Host "   1. Open PowerShell" -ForegroundColor White
    Write-Host "   2. cd test-applications\rbi-compliance-chatbot" -ForegroundColor White
    Write-Host "   3. uv sync  (install dependencies)" -ForegroundColor White
    Write-Host "   4. `$env:TRUSTCHAIN_TRACE_URL = 'http://127.0.0.1:8010'" -ForegroundColor White
    Write-Host "   5. uv run uvicorn chatbot.main:app --host 127.0.0.1 --port 8090" -ForegroundColor White
}

Write-Host ""
Write-Host "4. Alternative: Skip chatbot demo for now" -ForegroundColor Cyan
Write-Host ""
Write-Host "   You can still see:" -ForegroundColor White
Write-Host "   - Updated landing page: http://127.0.0.1:8010" -ForegroundColor White
Write-Host "   - Documentation: http://127.0.0.1:8010/docs/" -ForegroundColor White
Write-Host "   - Automated agent demo: cd examples\coding-agent-self-audit && python demo.py" -ForegroundColor White
Write-Host ""
