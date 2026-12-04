param(
    [switch]$NoBuild,
    [switch]$PlatformOnly
)

$ErrorActionPreference = "Stop"
$RepoRoot = Resolve-Path (Join-Path $PSScriptRoot "..")
Set-Location $RepoRoot
$env:PROHORI_REMEDIATION_SIMULATOR_ENABLED = "false"
$env:PROHORI_SIMULATOR_FAULTS_ENABLED = "false"

Write-Host "=== PROHORI.AI Customer Integration Demo ===" -ForegroundColor Cyan

docker version *> $null
if ($LASTEXITCODE -ne 0) {
    throw "Docker is unavailable. Start Docker Desktop and retry. No project data was changed."
}
docker compose version *> $null
if ($LASTEXITCODE -ne 0) { throw "Docker Compose v2 is unavailable." }
if (-not (Get-Command node -ErrorAction SilentlyContinue)) { throw "Node.js 20+ is required for DemoShop." }
if (-not (Get-Command pnpm -ErrorAction SilentlyContinue)) { throw "pnpm is required for DemoShop." }

if (-not (Test-Path ".env")) {
    Copy-Item ".env.example" ".env"
    Write-Host "Created .env from .env.example." -ForegroundColor Yellow
}

$ComposeArgs = @("-f", "compose.yaml", "-f", "infrastructure/compose.ha.yaml")
docker compose @ComposeArgs config --quiet
if ($LASTEXITCODE -ne 0) { throw "Docker Compose configuration validation failed." }

if (-not $NoBuild) {
    Write-Host "Building platform images..." -ForegroundColor Cyan
    docker compose @ComposeArgs build backend backend-b worker migrate frontend
    if ($LASTEXITCODE -ne 0) { throw "Docker image build failed." }
}

Write-Host "Starting PostgreSQL without resetting its volume..." -ForegroundColor Cyan
docker compose @ComposeArgs up -d --wait postgres
if ($LASTEXITCODE -ne 0) { throw "PostgreSQL startup failed." }

Write-Host "Applying coordinated forward-only migrations..." -ForegroundColor Cyan
docker compose @ComposeArgs run --rm --no-deps migrate
if ($LASTEXITCODE -ne 0) { throw "Database migration failed." }

Write-Host "Starting the HA platform with the simulator disabled..." -ForegroundColor Cyan
docker compose @ComposeArgs up -d --wait
if ($LASTEXITCODE -ne 0) { throw "Platform startup failed." }

$Deadline = (Get-Date).AddSeconds(60)
$Ready = $false
while ((Get-Date) -lt $Deadline) {
    try {
        $Response = Invoke-RestMethod -Uri "http://localhost:8000/ready" -TimeoutSec 3
        if ($Response.ready -eq $true) { $Ready = $true; break }
    } catch {
        Start-Sleep -Seconds 2
    }
}
if (-not $Ready) { throw "API /ready did not become ready within 60 seconds." }

Write-Host ""
Write-Host "PROHORI.AI platform is ready" -ForegroundColor Green
Write-Host "  Frontend        : http://localhost:5173"
Write-Host "  API / OTLP      : http://localhost:8000"
Write-Host "  Internal OTLP   : loopback-only; customer traffic must use the API gateway"
Write-Host "  Simulator       : disabled"

if ($PlatformOnly) {
    Write-Host "  DemoShop        : not started (-PlatformOnly)"
    exit 0
}

$IngestionKey = $env:PROHORI_DEMOSHOP_API_KEY
if ([string]::IsNullOrWhiteSpace($IngestionKey)) {
    Write-Host ""
    Write-Host "DemoShop was not started because PROHORI_DEMOSHOP_API_KEY is unset." -ForegroundColor Yellow
    Write-Host "Register at the frontend, create a project/key, set the key in this shell, then rerun with -NoBuild:"
    Write-Host '  $env:PROHORI_DEMOSHOP_API_KEY = "<full key shown once>"'
    Write-Host "  powershell -ExecutionPolicy Bypass -File scripts/start-customer-demo.ps1 -NoBuild"
    Write-Host "The launcher never prints or stores the key."
    exit 0
}
if ($IngestionKey -notmatch '^ph_live_[A-Za-z0-9_-]{32,}$') {
    throw "PROHORI_DEMOSHOP_API_KEY does not match the expected ph_live_ format."
}

Push-Location "examples/demoshop"
try {
    pnpm install --frozen-lockfile
    if ($LASTEXITCODE -ne 0) { throw "DemoShop dependency installation failed." }
    pnpm check
    if ($LASTEXITCODE -ne 0) { throw "DemoShop syntax validation failed." }
} finally {
    Pop-Location
}

New-Item -ItemType Directory -Force "tmp/customer-demo" | Out-Null
$env:PROHORI_API_KEY = $IngestionKey
$env:OTEL_EXPORTER_OTLP_ENDPOINT = "http://localhost:8000"
$env:OTEL_SERVICE_NAME = "demoshop-api"
$env:DEPLOYMENT_ENVIRONMENT = "development"
$env:DEMOSHOP_ENABLE_FAULTS = "true"
$env:HOST = "127.0.0.1"
$env:PORT = "3001"

$Pnpm = (Get-Command pnpm).Source
$Process = Start-Process -FilePath $Pnpm -ArgumentList "start" -WorkingDirectory (Join-Path $RepoRoot "examples/demoshop") -WindowStyle Hidden -PassThru -RedirectStandardOutput (Join-Path $RepoRoot "tmp/customer-demo/demoshop.stdout.log") -RedirectStandardError (Join-Path $RepoRoot "tmp/customer-demo/demoshop.stderr.log")
Set-Content -LiteralPath "tmp/customer-demo/demoshop.pid" -Value $Process.Id

$DemoDeadline = (Get-Date).AddSeconds(30)
$DemoReady = $false
while ((Get-Date) -lt $DemoDeadline) {
    try {
        $Health = Invoke-RestMethod -Uri "http://localhost:3001/health" -TimeoutSec 2
        if ($Health.status -eq "ok") { $DemoReady = $true; break }
    } catch {
        Start-Sleep -Seconds 1
    }
}
if (-not $DemoReady) {
    throw "DemoShop did not become ready. Inspect tmp/customer-demo/demoshop.stderr.log (the ingestion key is never logged)."
}

Write-Host ""
Write-Host "Customer demo is ready" -ForegroundColor Green
Write-Host "  DemoShop        : http://localhost:3001"
Write-Host "  DemoShop PID    : recorded in tmp/customer-demo/demoshop.pid"
Write-Host "  Ingestion key   : present in process environment; never printed or persisted"
Write-Host "Generate healthy checkout traffic, then use the opt-in fault controls to produce a supported incident."
