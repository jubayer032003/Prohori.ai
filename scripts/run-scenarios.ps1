param(
    [string]$Scenario = "",
    [ValidateSet("flagship", "all")]
    [string]$Suite = "flagship",
    [ValidateSet("deterministic", "live_ai")]
    [string]$Mode = "deterministic",
    [string]$ApiUrl = "http://localhost:8000"
)

$ErrorActionPreference = "Stop"
$RepoRoot = Resolve-Path (Join-Path $PSScriptRoot "..")
Set-Location $RepoRoot

$Python = if (Test-Path "backend/.venv/Scripts/python.exe") { "backend/.venv/Scripts/python.exe" } else { "python" }
$ArgsList = @("scripts/run_scenarios.py", "--suite", $Suite, "--mode", $Mode, "--api-url", $ApiUrl)
if ($Scenario) {
    $ArgsList += @("--scenario", $Scenario)
}

& $Python @ArgsList
exit $LASTEXITCODE
