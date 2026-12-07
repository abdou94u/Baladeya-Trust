# STOP_PROJECT.ps1 — arrête les processus lancés par RUN_PROJECT.ps1.
$ErrorActionPreference = "SilentlyContinue"
$root = Split-Path -Parent $MyInvocation.MyCommand.Path
$runDir = Join-Path $root ".run"

if (-not (Test-Path $runDir)) {
    Write-Host "Aucun fichier .run : rien à arrêter." -ForegroundColor DarkGray
    exit 0
}

foreach ($name in @("web", "grpc", "ganache")) {
    $pidFile = Join-Path $runDir "$name.pid"
    if (Test-Path $pidFile) {
        $processId = Get-Content $pidFile | Select-Object -First 1
        try {
            $proc = Get-Process -Id $processId -ErrorAction Stop
            Stop-Process -Id $processId -Force -ErrorAction Stop
            Write-Host "  arrêté : $name (PID $processId)" -ForegroundColor Green
        } catch {
            Write-Host "  déjà arrêté : $name (PID $processId)" -ForegroundColor DarkGray
        }
        Remove-Item $pidFile -Force
    }
}

# Ganache lancé via npx : tuer aussi le processus node enfant resté sur :8545.
$conn = Get-NetTCPConnection -LocalPort 8545 -State Listen -ErrorAction SilentlyContinue
foreach ($c in $conn) {
    try {
        Stop-Process -Id $c.OwningProcess -Force -ErrorAction Stop
        Write-Host "  arrêté : processus sur :8545 (PID $($c.OwningProcess))" -ForegroundColor Green
    } catch {}
}

Write-Host "Baladiya-Trust arrêté." -ForegroundColor Cyan
