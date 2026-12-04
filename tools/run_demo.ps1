# BoardSentinel demo runner (ASCII prompts for Windows PowerShell)
# Usage: powershell -NoProfile -ExecutionPolicy Bypass -File .\tools\run_demo.ps1

$ErrorActionPreference = "Continue"
$env:PYTHONUTF8 = "1"
Set-Location (Resolve-Path (Join-Path $PSScriptRoot ".."))

function Show-Step {
    param([string]$Title, [string]$Command)
    Write-Host ""
    Write-Host "=== $Title ===" -ForegroundColor Cyan
    Write-Host "PS> $Command" -ForegroundColor Yellow
    Invoke-Expression $Command
    Write-Host "exit=$LASTEXITCODE" -ForegroundColor DarkGray
    Read-Host "Press Enter to continue"
}

Write-Host "BoardSentinel demo - v0.1.1" -ForegroundColor Green
Write-Host "Repo: https://github.com/pwdh2026/boardsentinel" -ForegroundColor DarkGray
Read-Host "Press Enter to start"

Show-Step "1. Version" "python -m boardsentinel --version"
Show-Step "2. Clean project gate (PASS)" "python -m boardsentinel gate cases/case1-clean/project --html demo-clean.html"
Show-Step "3. Semantic diff (NET_SPLIT)" "python -m boardsentinel diff cases/case2-net-split/base cases/case2-net-split/head"
Show-Step "4. Blocked gate (exit 1)" "python -m boardsentinel gate cases/case2-net-split/head --base cases/case2-net-split/base --html demo-block.html"

Write-Host ""
Write-Host "Opening the HTML report..." -ForegroundColor Cyan
Start-Process (Join-Path (Get-Location) "demo-block.html")
Read-Host "Show the report in the browser, then press Enter"

Show-Step "5. CAM package check (PASS)" "python -m boardsentinel gate cases/case1-clean/project --artifacts tests/fixtures/blink-exports"
Show-Step "6. CAM missing drill (exit 1)" "python -m boardsentinel gate cases/case1-clean/project --artifacts cases/case4-cam-missing-drill/exports"

Write-Host ""
Write-Host "Opening GitHub Actions / release..." -ForegroundColor Cyan
Start-Process "https://github.com/pwdh2026/boardsentinel/actions"
Read-Host "Show CI/release, then stop the recording"
Write-Host "Demo finished." -ForegroundColor Green