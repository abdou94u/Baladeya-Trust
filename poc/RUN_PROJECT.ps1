# RUN_PROJECT.ps1 — démarre toute la pile Baladiya-Trust en local.
#   .\RUN_PROJECT.ps1            # seed + Ganache (si dispo) + uvicorn + gRPC
#   .\RUN_PROJECT.ps1 -NoSeed    # garde la base existante
#   .\RUN_PROJECT.ps1 -NoChain   # ne démarre pas Ganache / ne déploie pas
#
# Arrêt : .\STOP_PROJECT.ps1
param(
    [switch]$NoSeed,
    [switch]$NoChain
)

$ErrorActionPreference = "Stop"
$root = Split-Path -Parent $MyInvocation.MyCommand.Path
Set-Location $root

$py = Join-Path $root ".venv\Scripts\python.exe"
if (-not (Test-Path $py)) {
    Write-Host "ERREUR : .venv introuvable. Créez-le d'abord :" -ForegroundColor Red
    Write-Host "  python -m venv .venv"
    Write-Host "  .\.venv\Scripts\Activate.ps1"
    Write-Host "  pip install -r requirements.txt"
    exit 1
}

$runDir = Join-Path $root ".run"
New-Item -ItemType Directory -Force -Path $runDir | Out-Null

function Test-Port([int]$port) {
    try {
        $client = New-Object Net.Sockets.TcpClient
        $client.Connect("127.0.0.1", $port)
        $client.Close()
        return $true
    } catch {
        return $false
    }
}

function Save-Pid($name, $proc) {
    $proc.Id | Set-Content (Join-Path $runDir "$name.pid")
}

Write-Host "== Baladiya-Trust : démarrage ==" -ForegroundColor Cyan

# ---------------------------------------------------------------- base
Write-Host "[1/5] migrations" -ForegroundColor Yellow
& $py manage.py migrate --noinput | Out-Null

if (-not $NoSeed) {
    Write-Host "[2/5] jeu de données initial (remet les données à zéro)" -ForegroundColor Yellow
    & $py manage.py seed_demo --reset
} else {
    Write-Host "[2/5] seed ignoré (-NoSeed)" -ForegroundColor DarkGray
}

# ---------------------------------------------------------------- chaîne locale
$chainUp = Test-Port 8545
if (-not $NoChain -and -not $chainUp) {
    $npx = Get-Command npx -ErrorAction SilentlyContinue
    if ($npx) {
        Write-Host "[3/5] Ganache sur :8545 (remplace Anvil)" -ForegroundColor Yellow
        $ganache = Start-Process -FilePath "npx.cmd" `
            -ArgumentList "--yes", "ganache", "--port", "8545", "--chain.chainId", "31337", "--wallet.deterministic" `
            -WindowStyle Hidden -PassThru `
            -RedirectStandardOutput (Join-Path $runDir "ganache.log") `
            -RedirectStandardError (Join-Path $runDir "ganache.err")
        Save-Pid "ganache" $ganache
        Start-Sleep -Seconds 7
        $chainUp = Test-Port 8545
    } else {
        Write-Host "[3/5] npx absent : chaîne locale désactivée (fallback hash local)" -ForegroundColor DarkGray
    }
} else {
    Write-Host "[3/5] chaîne déjà disponible ou désactivée" -ForegroundColor DarkGray
}

if ($chainUp -and -not $NoChain) {
    $env:WEB3_RPC_URL = "http://127.0.0.1:8545"
    $env:WEB3_CHAIN_ID = "31337"
    $env:AUDITOR_PRIVATE_KEY = "0x4f3edf983ac636a65a842ce7c78d9aa706d3b113bce9c46f30d7d21715b23b1d"
    Write-Host "      déploiement du contrat BaladiyaTreasury" -ForegroundColor Yellow
    try {
        & $py blockchain/deploy.py | Select-Object -Last 3
    } catch {
        Write-Host "      déploiement impossible : fallback local" -ForegroundColor DarkYellow
    }
}

# ---------------------------------------------------------------- web (ASGI)
$env:POC_LLM = "0"
if (-not (Test-Port 8000)) {
    Write-Host "[4/5] uvicorn (REST + GraphQL + SSE + dashboard) sur :8000" -ForegroundColor Yellow
    $web = Start-Process -FilePath $py `
        -ArgumentList "-m", "uvicorn", "config.asgi:application", "--host", "127.0.0.1", "--port", "8000" `
        -WindowStyle Hidden -PassThru `
        -RedirectStandardOutput (Join-Path $runDir "web.log") `
        -RedirectStandardError (Join-Path $runDir "web.err")
    Save-Pid "web" $web
    Start-Sleep -Seconds 4
} else {
    Write-Host "[4/5] :8000 déjà occupé : serveur web non relancé" -ForegroundColor DarkGray
}

# ---------------------------------------------------------------- gRPC
if (-not (Test-Port 50051)) {
    Write-Host "[5/5] serveur gRPC sur :50051" -ForegroundColor Yellow
    $grpc = Start-Process -FilePath $py `
        -ArgumentList "grpc_service/server.py" `
        -WindowStyle Hidden -PassThru `
        -RedirectStandardOutput (Join-Path $runDir "grpc.log") `
        -RedirectStandardError (Join-Path $runDir "grpc.err")
    Save-Pid "grpc" $grpc
    Start-Sleep -Seconds 2
} else {
    Write-Host "[5/5] :50051 déjà occupé : serveur gRPC non relancé" -ForegroundColor DarkGray
}

# ---------------------------------------------------------------- vérification
Write-Host ""
Write-Host "== état ==" -ForegroundColor Cyan
$checks = @(
    @{ Name = "Web";       Port = 8000 },
    @{ Name = "gRPC";      Port = 50051 },
    @{ Name = "Chaîne";    Port = 8545 }
)
foreach ($c in $checks) {
    if (Test-Port $c.Port) {
        Write-Host ("  {0,-8} :{1}  OPEN" -f $c.Name, $c.Port) -ForegroundColor Green
    } else {
        Write-Host ("  {0,-8} :{1}  CLOSED" -f $c.Name, $c.Port) -ForegroundColor DarkYellow
    }
}

$health = $null
for ($i = 0; $i -lt 10 -and -not $health; $i++) {
    try {
        $health = Invoke-RestMethod "http://127.0.0.1:8000/api/health/" -TimeoutSec 5
    } catch {
        Start-Sleep -Seconds 2
    }
}
if ($health) {
    Write-Host "  health  : $($health.status)" -ForegroundColor Green
} else {
    Write-Host "  health  : indisponible (voir .run\web.err)" -ForegroundColor Red
}

Write-Host ""
Write-Host "  Dashboard : http://127.0.0.1:8000/dashboard/" -ForegroundColor Cyan
Write-Host "  GraphQL   : http://127.0.0.1:8000/graphql/" -ForegroundColor Cyan
Write-Host "  Arrêt     : .\STOP_PROJECT.ps1" -ForegroundColor Cyan
Write-Host ""
