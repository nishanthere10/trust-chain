# Full Demo Test - Verify All Metrics Populate
# Run this to test the complete demo flow before recording

Write-Host ""
Write-Host "======================================================================" -ForegroundColor Cyan
Write-Host "  DOCKET FULL DEMO TEST" -ForegroundColor Cyan
Write-Host "======================================================================" -ForegroundColor Cyan
Write-Host ""

$ErrorActionPreference = "Stop"

# Check prerequisites
Write-Host "Checking prerequisites..." -ForegroundColor Yellow
Write-Host ""

# 1. Check Docket server
try {
    $health = Invoke-RestMethod -Uri "http://127.0.0.1:5050/api/v1/health" -TimeoutSec 2
    Write-Host "[OK] Docket server running on port 5050" -ForegroundColor Green
} catch {
    Write-Host "[ERROR] Docket server not running" -ForegroundColor Red
    Write-Host "Start it with: cd docket\server; uv run trustchain serve --host 127.0.0.1 --port 5050" -ForegroundColor Yellow
    exit 1
}

# 2. Check RBI chatbot
try {
    $response = Invoke-WebRequest -Uri "http://127.0.0.1:8090/" -TimeoutSec 2 -UseBasicParsing
    Write-Host "[OK] RBI chatbot running on port 8090" -ForegroundColor Green
} catch {
    Write-Host "[ERROR] RBI chatbot not running" -ForegroundColor Red
    Write-Host "Start it with: .\RUN_RBI_CHATBOT.cmd" -ForegroundColor Yellow
    exit 1
}

Write-Host ""
Write-Host "======================================================================" -ForegroundColor Cyan
Write-Host "  TEST 1: Trace Capture" -ForegroundColor Cyan
Write-Host "======================================================================" -ForegroundColor Cyan
Write-Host ""

# Get initial trace count
$initialTraces = Invoke-RestMethod -Uri "http://127.0.0.1:5050/api/v1/traces" -TimeoutSec 5
$initialCount = $initialTraces.Count
Write-Host "Initial traces: $initialCount" -ForegroundColor Gray
Write-Host ""

# Send test query
Write-Host "Sending test query to RBI chatbot..." -ForegroundColor Yellow

$query = "What are the permitted contact hours in the RBI circular?"
$body = @{ query = $query } | ConvertTo-Json

$startTime = Get-Date
$result = Invoke-RestMethod -Uri "http://127.0.0.1:8090/chat" -Method Post -Body $body -ContentType "application/json" -TimeoutSec 30
$elapsed = ((Get-Date) - $startTime).TotalMilliseconds

Write-Host "[OK] Chatbot responded in $([int]$elapsed)ms" -ForegroundColor Green
Write-Host ""

# Verify response
Write-Host "Response received:" -ForegroundColor Cyan
Write-Host "  Answer length: $($result.answer.Length) characters" -ForegroundColor White
if ($result.trace_id) {
    Write-Host "  Trace ID: $($result.trace_id)" -ForegroundColor White
}
if ($result.response_time_ms) {
    Write-Host "  Server time: $($result.response_time_ms)ms" -ForegroundColor White
}
Write-Host ""

# Wait for trace to arrive
Write-Host "Waiting for trace to be captured..." -ForegroundColor Yellow
Start-Sleep -Seconds 2

# Get updated traces
$updatedTraces = Invoke-RestMethod -Uri "http://127.0.0.1:5050/api/v1/traces" -TimeoutSec 5
$newCount = $updatedTraces.Count

if ($newCount -gt $initialCount) {
    Write-Host "[OK] New trace captured! ($initialCount -> $newCount)" -ForegroundColor Green
    Write-Host ""
    
    # Get latest trace details
    $latestTrace = $updatedTraces[0]
    
    Write-Host "Trace details:" -ForegroundColor Cyan
    Write-Host "  ID: $($latestTrace.id)" -ForegroundColor White
    Write-Host "  Name: $($latestTrace.name)" -ForegroundColor White
    Write-Host "  Duration: $($latestTrace.duration_ms)ms" -ForegroundColor White
    Write-Host "  Spans: $($latestTrace.span_count)" -ForegroundColor White
    Write-Host "  Status: $($latestTrace.status)" -ForegroundColor White
    Write-Host ""
    
    # Verify metrics populated
    $metrics = @(
        @{ name = "Trace ID"; value = $latestTrace.id; required = $true },
        @{ name = "Duration"; value = $latestTrace.duration_ms; required = $true },
        @{ name = "Span count"; value = $latestTrace.span_count; required = $true },
        @{ name = "Status"; value = $latestTrace.status; required = $true }
    )
    
    Write-Host "Metrics verification:" -ForegroundColor Cyan
    $allPresent = $true
    foreach ($metric in $metrics) {
        if ($metric.value) {
            Write-Host "  [OK] $($metric.name): $($metric.value)" -ForegroundColor Green
        } else {
            Write-Host "  [MISSING] $($metric.name)" -ForegroundColor Red
            if ($metric.required) {
                $allPresent = $false
            }
        }
    }
    Write-Host ""
    
    if ($allPresent) {
        Write-Host "[SUCCESS] All required metrics present" -ForegroundColor Green
    } else {
        Write-Host "[WARNING] Some metrics missing" -ForegroundColor Yellow
    }
    
} else {
    Write-Host "[WARNING] No new trace captured" -ForegroundColor Yellow
    Write-Host "Check TRUSTCHAIN_TRACE_URL in chatbot environment" -ForegroundColor Gray
}

Write-Host ""
Write-Host "======================================================================" -ForegroundColor Cyan
Write-Host "  TEST 2: MCP evaluate_action" -ForegroundColor Cyan
Write-Host "======================================================================" -ForegroundColor Cyan
Write-Host ""

Write-Host "Running MCP tool test..." -ForegroundColor Yellow
Write-Host ""

$env:PYTHONIOENCODING = "utf-8"
$testResult = & python test-evaluate-action.py

if ($LASTEXITCODE -eq 0) {
    Write-Host ""
    Write-Host "[SUCCESS] MCP evaluate_action test passed" -ForegroundColor Green
} else {
    Write-Host ""
    Write-Host "[FAILED] MCP evaluate_action test failed" -ForegroundColor Red
}

Write-Host ""
Write-Host "======================================================================" -ForegroundColor Cyan
Write-Host "  TEST 3: Conflicting Decisions" -ForegroundColor Cyan
Write-Host "======================================================================" -ForegroundColor Cyan
Write-Host ""

Write-Host "Running conflicting decisions demo..." -ForegroundColor Yellow
Write-Host ""

$conflictResult = & python examples/conflicting-decisions-demo.py

if ($LASTEXITCODE -eq 0) {
    Write-Host ""
    Write-Host "[SUCCESS] Conflicting decisions demo completed" -ForegroundColor Green
} else {
    Write-Host ""
    Write-Host "[FAILED] Conflicting decisions demo failed" -ForegroundColor Red
}

Write-Host ""
Write-Host "======================================================================" -ForegroundColor Cyan
Write-Host "  DEMO READINESS CHECK" -ForegroundColor Cyan
Write-Host "======================================================================" -ForegroundColor Cyan
Write-Host ""

$checks = @(
    @{ name = "Docket server running"; status = $true },
    @{ name = "RBI chatbot running"; status = $true },
    @{ name = "Trace capture working"; status = ($newCount -gt $initialCount) },
    @{ name = "MCP tools working"; status = ($LASTEXITCODE -eq 0) },
    @{ name = "All metrics populated"; status = $allPresent }
)

Write-Host "Readiness checklist:" -ForegroundColor Cyan
foreach ($check in $checks) {
    if ($check.status) {
        Write-Host "  [OK] $($check.name)" -ForegroundColor Green
    } else {
        Write-Host "  [FAIL] $($check.name)" -ForegroundColor Red
    }
}

Write-Host ""
Write-Host "Browser tabs to open for demo:" -ForegroundColor Yellow
Write-Host "  1. RBI Chatbot:    http://127.0.0.1:8090" -ForegroundColor White
Write-Host "  2. Docket Traces:  http://127.0.0.1:5050/traces" -ForegroundColor White
Write-Host "  3. Docket Workbench: http://127.0.0.1:5050/workbench" -ForegroundColor White
Write-Host "  4. MCP Tools:      http://127.0.0.1:5050/connect" -ForegroundColor White
Write-Host ""

$allPassed = $true
foreach ($check in $checks) {
    if (-not $check.status) {
        $allPassed = $false
        break
    }
}

if ($allPassed) {
    Write-Host "======================================================================" -ForegroundColor Green
    Write-Host "  ALL CHECKS PASSED - READY FOR DEMO RECORDING" -ForegroundColor Green
    Write-Host "======================================================================" -ForegroundColor Green
    Write-Host ""
    Write-Host "Next steps:" -ForegroundColor Cyan
    Write-Host "1. Open all 4 browser tabs" -ForegroundColor White
    Write-Host "2. Start screen recording" -ForegroundColor White
    Write-Host "3. Follow DEMO_SCRIPT.md" -ForegroundColor White
    Write-Host "4. Record the demo (4:30 minutes)" -ForegroundColor White
    Write-Host ""
} else {
    Write-Host "======================================================================" -ForegroundColor Red
    Write-Host "  SOME CHECKS FAILED - FIX ISSUES BEFORE RECORDING" -ForegroundColor Red
    Write-Host "======================================================================" -ForegroundColor Red
    Write-Host ""
}
