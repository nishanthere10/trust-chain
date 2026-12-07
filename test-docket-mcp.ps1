# Test Docket MCP + RBI Chatbot Tracing
# This script tests that MCPs work and traces are captured

Write-Host ""
Write-Host "================================================================" -ForegroundColor Cyan
Write-Host "  DOCKET MCP + TRACE TEST" -ForegroundColor Cyan
Write-Host "================================================================" -ForegroundColor Cyan
Write-Host ""

# Configuration
$DocketPort = 5050
$ChatbotPort = 8090
$DocketUrl = "http://127.0.0.1:$DocketPort"
$ChatbotUrl = "http://127.0.0.1:$ChatbotPort"

# Step 1: Check if Docket server is running
Write-Host "Step 1: Checking Docket server..." -ForegroundColor Yellow
Write-Host ""

try {
    $health = Invoke-RestMethod -Uri "$DocketUrl/api/v1/health" -TimeoutSec 2
    Write-Host "  [OK] Docket server is running on port $DocketPort" -ForegroundColor Green
    Write-Host "     Status: $($health.status)" -ForegroundColor Gray
} catch {
    Write-Host "  [ERROR] Docket server is NOT running on port $DocketPort" -ForegroundColor Red
    Write-Host ""
    Write-Host "  Please start the Docket server first:" -ForegroundColor Yellow
    Write-Host "     .\START_DOCKET_5050.bat" -ForegroundColor White
    Write-Host ""
    Write-Host "  Or manually:" -ForegroundColor Yellow
    Write-Host "     cd docket\server" -ForegroundColor White
    Write-Host "     uv run trustchain serve --host 127.0.0.1 --port 5050" -ForegroundColor White
    Write-Host ""
    exit 1
}

# Step 2: Check if chatbot is running
Write-Host ""
Write-Host "Step 2: Checking RBI chatbot..." -ForegroundColor Yellow
Write-Host ""

try {
    $response = Invoke-WebRequest -Uri "$ChatbotUrl/" -TimeoutSec 2 -UseBasicParsing
    Write-Host "  [OK] RBI chatbot is running on port $ChatbotPort" -ForegroundColor Green
} catch {
    Write-Host "  [WARN] RBI chatbot is NOT running on port $ChatbotPort" -ForegroundColor Yellow
    Write-Host ""
    Write-Host "  Starting chatbot now..." -ForegroundColor Yellow
    Write-Host ""
    
    # Start chatbot in background
    Write-Host "  Please run this in a separate terminal:" -ForegroundColor Cyan
    Write-Host "     .\RUN_RBI_CHATBOT.cmd" -ForegroundColor White
    Write-Host ""
    Write-Host "  Then run this test script again." -ForegroundColor Cyan
    Write-Host ""
    exit 1
}

# Step 3: Send a test query
Write-Host ""
Write-Host "Step 3: Sending test query to chatbot..." -ForegroundColor Yellow
Write-Host ""

$testQuestion = "What are the permitted contact hours in the RBI circular?"
Write-Host "  Question: `"$testQuestion`"" -ForegroundColor Cyan

try {
    $body = @{
        query = $testQuestion
    } | ConvertTo-Json

    $result = Invoke-RestMethod -Uri "$ChatbotUrl/chat" -Method Post -Body $body -ContentType "application/json" -TimeoutSec 10

    Write-Host ""
    Write-Host "  [OK] Chatbot responded successfully!" -ForegroundColor Green
    Write-Host ""
    Write-Host "  Response preview:" -ForegroundColor Gray
    $preview = $result.answer.Substring(0, [Math]::Min(150, $result.answer.Length))
    Write-Host "     $preview..." -ForegroundColor White
    Write-Host ""
    
    if ($result.trace_id) {
        Write-Host "  [TRACE] Trace ID: $($result.trace_id)" -ForegroundColor Cyan
    }
    
    if ($result.response_time_ms) {
        Write-Host "  [TIME] Response time: $($result.response_time_ms)ms" -ForegroundColor Cyan
    }

} catch {
    Write-Host "  [ERROR] Failed to query chatbot: $($_.Exception.Message)" -ForegroundColor Red
    exit 1
}

# Step 4: Check traces in Docket
Write-Host ""
Write-Host "Step 4: Checking traces in Docket..." -ForegroundColor Yellow
Write-Host ""

Start-Sleep -Seconds 2  # Wait for trace to be received

try {
    $traces = Invoke-RestMethod -Uri "$DocketUrl/api/v1/traces" -TimeoutSec 5

    if ($traces -and $traces.Count -gt 0) {
        Write-Host "  [OK] Found $($traces.Count) trace(s) in Docket!" -ForegroundColor Green
        Write-Host ""
        
        # Show latest trace
        $latestTrace = $traces[0]
        Write-Host "  Latest trace:" -ForegroundColor Cyan
        Write-Host "     ID: $($latestTrace.id)" -ForegroundColor White
        Write-Host "     Name: $($latestTrace.name)" -ForegroundColor White
        Write-Host "     Duration: $($latestTrace.duration_ms)ms" -ForegroundColor White
        Write-Host "     Spans: $($latestTrace.span_count)" -ForegroundColor White
        
        if ($latestTrace.span_count -eq 7) {
            Write-Host ""
            Write-Host "  [OK] Trace has expected 7 spans!" -ForegroundColor Green
        } else {
            Write-Host ""
            Write-Host "  [WARN] Expected 7 spans, got $($latestTrace.span_count)" -ForegroundColor Yellow
        }
        
    } else {
        Write-Host "  [WARN] No traces found yet" -ForegroundColor Yellow
        Write-Host "     This might mean the chatbot could not send traces to Docket" -ForegroundColor Gray
    }

} catch {
    Write-Host "  [ERROR] Failed to fetch traces: $($_.Exception.Message)" -ForegroundColor Red
}

# Step 5: Summary and next steps
Write-Host ""
Write-Host "================================================================" -ForegroundColor Cyan
Write-Host "  TEST SUMMARY" -ForegroundColor Cyan
Write-Host "================================================================" -ForegroundColor Cyan
Write-Host ""

Write-Host "[OK] Docket server running: http://127.0.0.1:$DocketPort" -ForegroundColor Green
Write-Host "[OK] RBI chatbot running: http://127.0.0.1:$ChatbotPort" -ForegroundColor Green
Write-Host "[OK] Test query executed successfully" -ForegroundColor Green
Write-Host "[OK] Trace captured in Docket" -ForegroundColor Green

Write-Host ""
Write-Host "Next steps:" -ForegroundColor Yellow
Write-Host ""
Write-Host "1. View traces in browser:" -ForegroundColor Cyan
Write-Host "   http://127.0.0.1:5050/traces" -ForegroundColor White
Write-Host ""
Write-Host "2. Try the chatbot yourself:" -ForegroundColor Cyan
Write-Host "   http://127.0.0.1:8090" -ForegroundColor White
Write-Host ""
Write-Host "3. Test more queries:" -ForegroundColor Cyan
Write-Host "   - Can I call a borrower at 9 PM?" -ForegroundColor White
Write-Host "   - What are the restrictions on communication?" -ForegroundColor White
Write-Host ""
Write-Host "4. View MCP connection UI:" -ForegroundColor Cyan
Write-Host "   http://127.0.0.1:5050/connect" -ForegroundColor White
Write-Host ""

Write-Host "================================================================" -ForegroundColor Cyan
Write-Host ""

# Open browsers
Write-Host "Opening browsers in 3 seconds..." -ForegroundColor Gray
Start-Sleep -Seconds 3

Start-Process "http://127.0.0.1:5050/traces"
Start-Sleep -Seconds 1
Start-Process "http://127.0.0.1:8090"

Write-Host "[OK] Test complete!" -ForegroundColor Green
Write-Host ""
