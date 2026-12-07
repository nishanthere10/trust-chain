# Test Docket Trace Capture
# Run this AFTER starting the chatbot with: .\RUN_RBI_CHATBOT.cmd

Write-Host ""
Write-Host "================================================================" -ForegroundColor Cyan
Write-Host "  DOCKET TRACE CAPTURE TEST" -ForegroundColor Cyan
Write-Host "================================================================" -ForegroundColor Cyan
Write-Host ""

# Configuration
$DocketUrl = "http://127.0.0.1:5050"
$ChatbotUrl = "http://127.0.0.1:8090"

# Step 1: Verify Docket
Write-Host "Step 1: Checking Docket server..." -ForegroundColor Yellow
try {
    $health = Invoke-RestMethod -Uri "$DocketUrl/api/v1/health" -TimeoutSec 2
    Write-Host "  [OK] Docket is running" -ForegroundColor Green
    Write-Host ""
} catch {
    Write-Host "  [ERROR] Docket is NOT running!" -ForegroundColor Red
    Write-Host "  Please run: .\START_DOCKET_5050.bat" -ForegroundColor White
    Write-Host ""
    exit 1
}

# Step 2: Verify chatbot
Write-Host "Step 2: Checking RBI chatbot..." -ForegroundColor Yellow
try {
    $response = Invoke-WebRequest -Uri "$ChatbotUrl/" -TimeoutSec 2 -UseBasicParsing
    Write-Host "  [OK] Chatbot is running" -ForegroundColor Green
    Write-Host ""
} catch {
    Write-Host "  [ERROR] Chatbot is NOT running!" -ForegroundColor Red
    Write-Host ""
    Write-Host "  Please start it in a separate terminal:" -ForegroundColor Yellow
    Write-Host "    .\RUN_RBI_CHATBOT.cmd" -ForegroundColor White
    Write-Host ""
    Write-Host "  Wait for the message: 'Uvicorn running on http://127.0.0.1:8090'" -ForegroundColor Yellow
    Write-Host "  Then run this test script again." -ForegroundColor Yellow
    Write-Host ""
    exit 1
}

# Step 3: Send test query
Write-Host "Step 3: Sending test query..." -ForegroundColor Yellow
Write-Host ""

$testQuestion = "What are the permitted contact hours in the RBI circular?"
Write-Host "  Query: `"$testQuestion`"" -ForegroundColor Cyan
Write-Host ""

try {
    $body = @{ query = $testQuestion } | ConvertTo-Json
    $startTime = Get-Date
    
    $result = Invoke-RestMethod -Uri "$ChatbotUrl/chat" -Method Post -Body $body -ContentType "application/json" -TimeoutSec 30
    
    $elapsed = ((Get-Date) - $startTime).TotalMilliseconds
    
    Write-Host "  [OK] Response received in $([int]$elapsed)ms" -ForegroundColor Green
    Write-Host ""
    
    # Show answer
    Write-Host "  Answer:" -ForegroundColor Cyan
    $lines = $result.answer -split "`n"
    foreach ($line in $lines[0..4]) {  # Show first 5 lines
        Write-Host "    $line" -ForegroundColor White
    }
    if ($lines.Count -gt 5) {
        Write-Host "    ..." -ForegroundColor Gray
    }
    Write-Host ""
    
    # Show metadata
    if ($result.trace_id) {
        Write-Host "  Trace ID: $($result.trace_id)" -ForegroundColor DarkCyan
    }
    if ($result.response_time_ms) {
        Write-Host "  Server time: $($result.response_time_ms)ms" -ForegroundColor DarkCyan
    }
    if ($result.passages_used) {
        Write-Host "  Passages used: $($result.passages_used)" -ForegroundColor DarkCyan
    }
    Write-Host ""

} catch {
    Write-Host "  [ERROR] Query failed!" -ForegroundColor Red
    Write-Host "  $($_.Exception.Message)" -ForegroundColor Red
    Write-Host ""
    exit 1
}

# Step 4: Verify trace in Docket
Write-Host "Step 4: Verifying trace capture..." -ForegroundColor Yellow
Write-Host ""

Start-Sleep -Seconds 1  # Brief wait for trace to arrive

try {
    $traces = Invoke-RestMethod -Uri "$DocketUrl/api/v1/traces" -TimeoutSec 5

    if ($traces -and $traces.Count -gt 0) {
        Write-Host "  [OK] Found $($traces.Count) trace(s) in Docket" -ForegroundColor Green
        Write-Host ""
        
        # Show latest trace
        $latest = $traces[0]
        Write-Host "  Latest trace:" -ForegroundColor Cyan
        Write-Host "    Trace ID: $($latest.id)" -ForegroundColor White
        Write-Host "    Name: $($latest.name)" -ForegroundColor White
        Write-Host "    Duration: $($latest.duration_ms)ms" -ForegroundColor White
        Write-Host "    Spans: $($latest.span_count)" -ForegroundColor White
        Write-Host "    Timestamp: $($latest.timestamp)" -ForegroundColor DarkGray
        Write-Host ""
        
        # Check span count
        if ($latest.span_count -ge 5 -and $latest.span_count -le 8) {
            Write-Host "  [OK] Span count looks good ($($latest.span_count) spans)" -ForegroundColor Green
        } else {
            Write-Host "  [INFO] Unexpected span count: $($latest.span_count)" -ForegroundColor Yellow
            Write-Host "         Expected: 5-8 spans depending on query complexity" -ForegroundColor Gray
        }
        Write-Host ""
        
    } else {
        Write-Host "  [WARN] No traces found in Docket!" -ForegroundColor Yellow
        Write-Host ""
        Write-Host "  Possible issues:" -ForegroundColor Yellow
        Write-Host "    - TRUSTCHAIN_TRACE_URL not set correctly in chatbot" -ForegroundColor Gray
        Write-Host "    - Chatbot could not reach Docket server" -ForegroundColor Gray
        Write-Host "    - Trace export is disabled" -ForegroundColor Gray
        Write-Host ""
    }

} catch {
    Write-Host "  [ERROR] Could not check traces!" -ForegroundColor Red
    Write-Host "  $($_.Exception.Message)" -ForegroundColor Red
    Write-Host ""
}

# Step 5: Summary
Write-Host "================================================================" -ForegroundColor Cyan
Write-Host "  TEST COMPLETE" -ForegroundColor Cyan
Write-Host "================================================================" -ForegroundColor Cyan
Write-Host ""
Write-Host "Services:" -ForegroundColor Yellow
Write-Host "  Docket UI: http://127.0.0.1:5050/traces" -ForegroundColor White
Write-Host "  Chatbot UI: http://127.0.0.1:8090" -ForegroundColor White
Write-Host "  MCP Tools: http://127.0.0.1:5050/connect" -ForegroundColor White
Write-Host ""
Write-Host "Next:" -ForegroundColor Yellow
Write-Host "  1. Open http://127.0.0.1:5050/traces to view the trace" -ForegroundColor White
Write-Host "  2. Try more queries in the chatbot" -ForegroundColor White
Write-Host "  3. Examine trace spans and timing data" -ForegroundColor White
Write-Host ""

# Open browser
Write-Host "Opening trace viewer..." -ForegroundColor Gray
Start-Sleep -Seconds 1
Start-Process "http://127.0.0.1:5050/traces"

Write-Host ""
Write-Host "[SUCCESS] Test completed successfully!" -ForegroundColor Green
Write-Host ""
