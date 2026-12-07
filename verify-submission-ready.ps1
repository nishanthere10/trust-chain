# Verify submission is ready
Write-Host ""
Write-Host "=" * 70 -ForegroundColor Cyan
Write-Host "  DOCKET SUBMISSION VERIFICATION" -ForegroundColor Cyan
Write-Host "=" * 70 -ForegroundColor Cyan
Write-Host ""

$checks = @()

# 1. Check scan results exist
Write-Host "[1/8] Checking real-world validation..." -NoNewline
if (Test-Path "SCAN_RESULTS.md") {
    $content = Get-Content "SCAN_RESULTS.md" -Raw
    if ($content -match "10.*repositories") {
        Write-Host " OK" -ForegroundColor Green
        $checks += $true
    } else {
        Write-Host " WARN: Content incomplete" -ForegroundColor Yellow
        $checks += $false
    }
} else {
    Write-Host " MISSING" -ForegroundColor Red
    $checks += $false
}

# 2. Check scanned repos
Write-Host "[2/8] Checking scanned repositories..." -NoNewline
if (Test-Path "scanned-repos") {
    $repos = Get-ChildItem "scanned-repos" -Directory
    if ($repos.Count -ge 10) {
        Write-Host " OK ($($repos.Count) repos)" -ForegroundColor Green
        $checks += $true
    } else {
        Write-Host " WARN: Only $($repos.Count) repos" -ForegroundColor Yellow
        $checks += $false
    }
} else {
    Write-Host " MISSING" -ForegroundColor Red
    $checks += $false
}

# 3. Check MCP tools
Write-Host "[3/8] Checking MCP tools..." -NoNewline
try {
    $result = python test-mcp-direct.py 2>&1 | Out-String
    if ($result -match "14 total tools") {
        Write-Host " OK (14 tools)" -ForegroundColor Green
        $checks += $true
    } else {
        Write-Host " WARN: Expected 14 tools" -ForegroundColor Yellow
        $checks += $false
    }
} catch {
    Write-Host " ERROR" -ForegroundColor Red
    $checks += $false
}

# 4. Check README updated
Write-Host "[4/8] Checking README.md..." -NoNewline
if (Test-Path "README.md") {
    $content = Get-Content "README.md" -Raw
    if ($content -match "14 production MCP tools" -and $content -match "10 repositories") {
        Write-Host " OK" -ForegroundColor Green
        $checks += $true
    } else {
        Write-Host " WARN: Content not updated" -ForegroundColor Yellow
        $checks += $false
    }
} else {
    Write-Host " MISSING" -ForegroundColor Red
    $checks += $false
}

# 5. Check landing page updated
Write-Host "[5/8] Checking index.html..." -NoNewline
if (Test-Path "index.html") {
    $content = Get-Content "index.html" -Raw
    if ($content -match "10 real repositories" -and $content -match "14") {
        Write-Host " OK" -ForegroundColor Green
        $checks += $true
    } else {
        Write-Host " WARN: Validation banner missing" -ForegroundColor Yellow
        $checks += $false
    }
} else {
    Write-Host " MISSING" -ForegroundColor Red
    $checks += $false
}

# 6. Check demo materials
Write-Host "[6/8] Checking demo materials..." -NoNewline
if ((Test-Path "DEMO_SCRIPT.md") -and (Test-Path "DEMO_README.md")) {
    Write-Host " OK" -ForegroundColor Green
    $checks += $true
} else {
    Write-Host " MISSING" -ForegroundColor Red
    $checks += $false
}

# 7. Check documentation
Write-Host "[7/8] Checking documentation..." -NoNewline
$docs = @(
    "BRUTAL_AUDIT.md",
    "WINNING_MOVES.md",
    "FINAL_ACTION_PLAN.md",
    "EXECUTION_STATUS.md",
    "WORK_COMPLETE.md"
)
$missing_docs = $docs | Where-Object { -not (Test-Path $_) }
if ($missing_docs.Count -eq 0) {
    Write-Host " OK" -ForegroundColor Green
    $checks += $true
} else {
    Write-Host " WARN: Missing $($missing_docs.Count) docs" -ForegroundColor Yellow
    $checks += $false
}

# 8. Check server can start
Write-Host "[8/8] Checking Docket server..." -NoNewline
try {
    $proc = Start-Process -FilePath "uv" -ArgumentList "run","--project","docket/server","uvicorn","app.main:app","--host","127.0.0.1","--port","5050" -PassThru -WindowStyle Hidden
    Start-Sleep -Seconds 3
    
    if (-not $proc.HasExited) {
        Stop-Process -Id $proc.Id -Force -ErrorAction SilentlyContinue
        Write-Host " OK" -ForegroundColor Green
        $checks += $true
    } else {
        Write-Host " ERROR: Server exited" -ForegroundColor Red
        $checks += $false
    }
} catch {
    Write-Host " ERROR" -ForegroundColor Red
    $checks += $false
}

Write-Host ""
Write-Host "=" * 70 -ForegroundColor Cyan
Write-Host "  RESULTS" -ForegroundColor Cyan
Write-Host "=" * 70 -ForegroundColor Cyan
Write-Host ""

$passed = ($checks | Where-Object { $_ -eq $true }).Count
$total = $checks.Count
$percentage = [math]::Round(($passed / $total) * 100)

Write-Host "Checks passed: $passed/$total ($percentage%)" -ForegroundColor $(if ($percentage -ge 75) { "Green" } elseif ($percentage -ge 50) { "Yellow" } else { "Red" })
Write-Host ""

if ($percentage -ge 75) {
    Write-Host "READY FOR SUBMISSION" -ForegroundColor Green -BackgroundColor DarkGreen
    Write-Host ""
    Write-Host "Next steps:" -ForegroundColor Yellow
    Write-Host "1. Record demo video (4:30 min)" -ForegroundColor White
    Write-Host "2. Take screenshots" -ForegroundColor White
    Write-Host "3. Submit to hackathon" -ForegroundColor White
} elseif ($percentage -ge 50) {
    Write-Host "MOSTLY READY - FIX WARNINGS" -ForegroundColor Yellow -BackgroundColor DarkYellow
    Write-Host ""
    Write-Host "Review warnings above and fix critical issues" -ForegroundColor White
} else {
    Write-Host "NOT READY - FIX ERRORS" -ForegroundColor Red -BackgroundColor DarkRed
    Write-Host ""
    Write-Host "Critical components missing or broken" -ForegroundColor White
}

Write-Host ""
