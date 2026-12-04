$ErrorActionPreference = 'Stop'
Set-Location (Join-Path $PSScriptRoot '..')
& .\.venv\Scripts\python -m uvicorn backend.app.main:app --host 127.0.0.1 --port 8000
