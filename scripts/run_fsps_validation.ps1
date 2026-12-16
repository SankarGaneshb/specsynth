<#
.SYNOPSIS
    Build and run live python-fsps cross-validation (SPS-01) in Docker or WSL2 on Windows.
.EXAMPLE
    .\scripts\run_fsps_validation.ps1
    .\scripts\run_fsps_validation.ps1 -UseWSL
#>
[CmdletBinding()]
param(
    [switch]$UseWSL
)

$ErrorActionPreference = "Stop"
$RepoRoot = (Resolve-Path "$PSScriptRoot\..").Path

if (-not $UseWSL) {
    Write-Host "[*] Building specsynth-fsps-validator Docker image..." -ForegroundColor Cyan
    docker build -t specsynth-fsps-validator -f "$RepoRoot\scripts\docker\Dockerfile.fsps" "$RepoRoot\scripts\docker"
    if ($LASTEXITCODE -ne 0) { throw "Docker build failed." }

    Write-Host "[*] Running live python-fsps cross-validation (tests/test_cross_validation.py)..." -ForegroundColor Cyan
    docker run --rm -v "${RepoRoot}:/workspace" specsynth-fsps-validator pytest tests/test_cross_validation.py -v
    exit $LASTEXITCODE
} else {
    Write-Host "[*] Running live python-fsps cross-validation via WSL2..." -ForegroundColor Cyan
    $WslPath = ($RepoRoot -replace '\\', '/') -replace '^([A-Za-z]):', { "/mnt/" + $_.Groups[1].Value.ToLower() }
    wsl bash -lc "cd '$WslPath' && pytest tests/test_cross_validation.py -v"
    exit $LASTEXITCODE
}
