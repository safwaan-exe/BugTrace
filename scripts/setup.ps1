param([switch]$BuildRunner)
$ErrorActionPreference = 'Stop'
Set-Location (Join-Path $PSScriptRoot '..')
function Invoke-Step([scriptblock]$Action) {
    & $Action
    if ($LASTEXITCODE -ne 0) { throw "Setup failed (exit $LASTEXITCODE). Resolve the error and rerun." }
}
foreach ($tool in @('python', 'node', 'npm', 'git')) {
    if (-not (Get-Command $tool -ErrorAction SilentlyContinue)) { throw "Install $tool, then reopen PowerShell." }
}
if (-not (Test-Path .venv/Scripts/python.exe)) { Invoke-Step { python -m venv .venv } }
Invoke-Step { .\.venv\Scripts\python -m pip install -r requirements.lock.txt }
Invoke-Step { .\.venv\Scripts\python -m pip install --no-deps -e . }
Invoke-Step { npm ci }
if ($BuildRunner) {
    $engine = docker info --format '{{.OSType}}'
    if ($LASTEXITCODE -ne 0 -or $engine -ne 'linux') { throw 'Start Docker Desktop in Linux container mode.' }
    Invoke-Step { docker build -t bugtrace-runner:local -f docker/runner.Dockerfile docker }
}
Write-Host 'Dependencies installed. Start Docker Desktop and Ollama, then run .\.venv\Scripts\python scripts/doctor.py'
