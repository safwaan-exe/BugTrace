param(
    [switch]$Docker,
    [switch]$Browser,
    [switch]$Live,
    [switch]$PublicCase,
    [string]$Model = 'qwen2.5-coder:3b'
)
$ErrorActionPreference = 'Stop'
Set-Location (Join-Path $PSScriptRoot '..')
function Invoke-Step([string]$Name, [scriptblock]$Action) {
    Write-Host "`n== $Name =="
    & $Action
    if ($LASTEXITCODE -ne 0) { throw "$Name failed (exit $LASTEXITCODE). Later checks were not run." }
}
$names = @('BUGTRACE_DATA', 'BUGTRACE_DOCKER_TEST', 'BUGTRACE_MODEL', 'BUGTRACE_LIVE_E2E', 'BUGTRACE_E2E_STATIC', 'BUGTRACE_GITHUB_TEST', 'BUGTRACE_OLLAMA_TEST')
$saved = @{}
foreach ($name in $names) { $saved[$name] = [Environment]::GetEnvironmentVariable($name, 'Process') }
$output = '.bugtrace/checks/' + (Get-Date -Format 'yyyyMMdd-HHmmss-fff')
New-Item -ItemType Directory -Path $output | Out-Null
try {
    foreach ($name in $names) { [Environment]::SetEnvironmentVariable($name, $null, 'Process') }
    $env:BUGTRACE_DATA = "$output/unit-state"
    $env:BUGTRACE_MODEL = $Model
    if ($Docker -or $Live -or $PublicCase) {
        Invoke-Step 'Readiness' { .\.venv\Scripts\python scripts/doctor.py --model $Model --json "$output/doctor.json" }
        $env:BUGTRACE_DOCKER_TEST = '1'
    }
    Invoke-Step 'Backend tests' { .\.venv\Scripts\python -m pytest -q --junitxml="$output/pytest.xml" }
    Invoke-Step 'Python lint' { .\.venv\Scripts\python -m ruff check backend scripts docker/runner.py }
    Invoke-Step 'TypeScript' { npm run typecheck }
    Invoke-Step 'Frontend unit tests' { npm test }
    Invoke-Step 'Production build' { npm run build }
    if ($Browser -or $Live) {
        $env:BUGTRACE_E2E_STATIC = '1'
        if ($Live) { $env:BUGTRACE_LIVE_E2E = '1' }
        Invoke-Step 'Browser checks' { npm run test:e2e }
    }
    if ($PublicCase) {
        Invoke-Step 'Real upstream bug and model repair' { .\.venv\Scripts\python scripts/test_public_case.py --model $Model --output "$output/public-case" }
    }
    Write-Host "`nPASS: all selected checks completed. Reports: $output"
    Write-Host "Selected: Docker=$($Docker -or $Live -or $PublicCase), Browser=$($Browser -or $Live), Live=$Live, PublicCase=$PublicCase"
} finally {
    foreach ($name in $names) { [Environment]::SetEnvironmentVariable($name, $saved[$name], 'Process') }
}
