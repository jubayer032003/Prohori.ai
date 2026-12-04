$ErrorActionPreference = "Stop"
$RepoRoot = Resolve-Path (Join-Path $PSScriptRoot "..")
Set-Location $RepoRoot

$ComposeArgs = @(
    "-f", "compose.yaml",
    "-f", "infrastructure/compose.ha.yaml",
    "-f", "infrastructure/compose.demo.yaml"
)

# Never pass -v: preserve prohori-db and telemetry volumes.
$env:PROHORI_DEMO_OPERATOR_TOKEN = "stop-placeholder-token-not-used"
docker compose @ComposeArgs down
Write-Host "Stopped PROHORI.AI demonstration containers (volumes preserved)." -ForegroundColor Yellow
