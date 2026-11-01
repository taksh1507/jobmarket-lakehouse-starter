# ==============================================================================
# JobMarket Lakehouse — PowerShell Verification Script
# ==============================================================================

param (
    [string]$Source = "",
    [string]$Boards = "boards.example.json",
    [switch]$All
)

Write-Host ">>> Running JobMarket Lakehouse API Verification..." -ForegroundColor Cyan

if ($Source -ne "") {
    python -m jobmarket verify --source $Source --boards $Boards
} else {
    python -m jobmarket verify --all --boards $Boards
}

if ($LASTEXITCODE -eq 0) {
    Write-Host "`n>>> Verification completed successfully!" -ForegroundColor Green
    Write-Host ">>> Reports available in ./reports/" -ForegroundColor Green
} else {
    Write-Host "`n>>> Verification finished with errors." -ForegroundColor Red
}

