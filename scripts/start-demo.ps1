param(
    [switch]$NoBuild
)

$ErrorActionPreference = "Stop"
$RepoRoot = Resolve-Path (Join-Path $PSScriptRoot "..")
Set-Location $RepoRoot

Write-Host "=== PROHORI.AI Demonstration Launcher ===" -ForegroundColor Cyan

# 1. Verify Docker availability
docker version *> $null
if ($LASTEXITCODE -ne 0) {
    throw "Docker is unavailable. Start Docker Desktop and retry."
}
docker compose version *> $null
if ($LASTEXITCODE -ne 0) {
    throw "Docker Compose v2 is unavailable."
}

# 2. Ensure .env exists (without overwriting user's existing .env)
if (-not (Test-Path ".env")) {
    Copy-Item ".env.example" ".env"
    Write-Host "Created .env from .env.example" -ForegroundColor Yellow
}

# 3. Create or reuse private ephemeral operator token under ignored tmp/demo/
New-Item -ItemType Directory -Force "tmp/demo" | Out-Null
$TokenPath = Join-Path $RepoRoot "tmp/demo/operator-token"
if (-not (Test-Path $TokenPath)) {
    & "backend/.venv/Scripts/python.exe" -c "from secrets import token_urlsafe; from pathlib import Path; Path('tmp/demo/operator-token').write_text(token_urlsafe(32), encoding='utf-8')"
    if ($LASTEXITCODE -ne 0) {
        python -c "from secrets import token_urlsafe; from pathlib import Path; Path('tmp/demo/operator-token').write_text(token_urlsafe(32), encoding='utf-8')"
    }
}
$env:PROHORI_DEMO_OPERATOR_TOKEN = (Get-Content $TokenPath -Raw).Trim()
if ($env:PROHORI_DEMO_OPERATOR_TOKEN.Length -lt 20) {
    throw "Operator token in tmp/demo/operator-token must be at least 20 characters."
}

$ComposeArgs = @(
    "-f", "compose.yaml",
    "-f", "infrastructure/compose.ha.yaml",
    "-f", "infrastructure/compose.demo.yaml"
)

docker compose @ComposeArgs config --quiet
if ($LASTEXITCODE -ne 0) { throw "Docker Compose configuration validation failed." }

# 4. Build if requested
if (-not $NoBuild) {
    Write-Host "Building backend, worker, and frontend images..." -ForegroundColor Cyan
    docker compose @ComposeArgs build backend backend-b worker migrate frontend
    if ($LASTEXITCODE -ne 0) { throw "Docker image build failed." }
}

# 5. Start PostgreSQL and apply coordinated migrations + repeatable seed (preserving volumes)
Write-Host "Starting PostgreSQL and telemetry backends..." -ForegroundColor Cyan
docker compose @ComposeArgs up -d --wait postgres
if ($LASTEXITCODE -ne 0) { throw "PostgreSQL startup failed." }

Write-Host "Running coordinated Alembic migrations..." -ForegroundColor Cyan
docker compose @ComposeArgs run --rm --no-deps migrate
if ($LASTEXITCODE -ne 0) { throw "Database migration failed." }

Write-Host "Seeding Kolapata Pay service catalog..." -ForegroundColor Cyan
docker compose @ComposeArgs run --rm --no-deps backend python -m prohori.adapters.persistence.seed
if ($LASTEXITCODE -ne 0) { throw "Service catalog seed failed." }

# 6. Start all services
Write-Host "Starting PROHORI.AI HA demonstration stack..." -ForegroundColor Cyan
docker compose @ComposeArgs up -d --wait
if ($LASTEXITCODE -ne 0) { throw "Stack startup failed." }

# 7. Verify readiness
$Deadline = (Get-Date).AddSeconds(60)
$Ready = $false
while ((Get-Date) -lt $Deadline) {
    try {
        $R = Invoke-RestMethod -Uri "http://localhost:8000/ready" -TimeoutSec 3
        if ($R.ready -eq $true) {
            $Ready = $true
            break
        }
    } catch {
        Start-Sleep -Seconds 2
    }
}
if (-not $Ready) { throw "API /ready check did not become ready within 60s." }

$Readiness = Invoke-RestMethod -Uri "http://localhost:8000/api/v1/scenario-lab/readiness" -TimeoutSec 5

Write-Host ""
Write-Host "PROHORI.AI Demonstration Stack is READY" -ForegroundColor Green
Write-Host "  Frontend Console : http://localhost:5173"
Write-Host "  Scenario Lab     : http://localhost:5173/#scenario-lab"
Write-Host "  API Docs         : http://localhost:8000/docs"
Write-Host "  Environment      : $($Readiness.environment_label)"
Write-Host "  Simulator        : $(if ($Readiness.simulator_enabled) { 'ENABLED (isolated PostgreSQL)' } else { 'DISABLED' })"
Write-Host "  Primary Provider : $($Readiness.groq.provider) ($($Readiness.groq.model)) [$($Readiness.groq.status)]"
Write-Host "  Rules Fallback   : $($Readiness.rules_fallback.provider) [$($Readiness.rules_fallback.status)]"
Write-Host "  Fixtures Ready   : $($Readiness.fixtures_valid) / $($Readiness.fixtures_total)"
Write-Host "  Operator Token   : stored locally at tmp/demo/operator-token (not printed for security)"
Write-Host ""
