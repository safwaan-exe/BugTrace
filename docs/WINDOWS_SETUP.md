# Windows 11 setup

For the current Docker-ready workflow, start with [Testing BugTrace](TESTING.md).
It includes `setup.ps1 -BuildRunner`, `doctor.py`, automated application checks,
and a pinned real upstream bug that tests the local model's repair ability.

Prerequisites: Git, Node 22+, Python 3.10+, Ollama; Docker Desktop with WSL 2 for
repository execution. No dedicated GPU is required. Do not download large models
automatically. Keep only one model and one container active on a 16 GB machine.

From this repository in PowerShell:

```powershell
npm ci
python -m venv .venv
.\.venv\Scripts\python -m pip install -e ".[dev]"
npm run dev
```

In another terminal:

```powershell
.\.venv\Scripts\python -m uvicorn backend.app.main:app --host 127.0.0.1 --port 8000
```

Open http://localhost:3000 and explore the demo. Click Connect local engine in the
workspace to enable local APIs. No connection occurs before this action.

```powershell
Invoke-RestMethod http://127.0.0.1:8000/api/v1/health
ollama list
# Optional explicit model download, example only:
ollama pull qwen2.5-coder:1.5b
docker build -t bugtrace-runner:local -f docker/runner.Dockerfile docker
docker image inspect bugtrace-runner:local
```

Small quantized models may take roughly 1–3 GB disk and several GB RAM; check the
selected model's requirements. Larger context increases RAM use and latency.
Select an installed model and tune context/timeout/output limits in the workspace.
If Ollama is already running, do not start a second server. If unavailable, start
the Ollama application or `ollama serve`. No cloud inference fallback exists.

Docker Desktop needs virtualization, WSL 2 and a running Linux container engine.
Use `wsl --status` and `docker info` to diagnose setup. BugTrace's runner only
includes Python standard library and pytest; dependency-heavy repos are currently
unsupported. Build requires network, execution does not. Missing Docker never
enables host execution.

If Docker is installed but reports that its Linux engine cannot start and
`wsl --status` says WSL is not installed, open PowerShell as administrator:

```powershell
wsl --install --no-distribution
```

Restart Windows if the installer requests it, then open Docker Desktop or run
`docker desktop restart --timeout 60`. Confirm `docker info --format '{{.OSType}}'`
prints `linux` before building the runner. Docker manages its own Linux backend;
an additional Ubuntu installation is not required. See [Microsoft's WSL options](https://learn.microsoft.com/en-us/windows/wsl/basic-commands)
and [Docker's WSL backend guide](https://docs.docker.com/desktop/features/wsl/).

Checks:

```powershell
.\.venv\Scripts\python -m pytest -q
.\.venv\Scripts\python -m ruff check backend
npm test
npm run typecheck
npm run test:e2e
npm run build
```

Playwright uses installed Microsoft Edge; install Edge if absent. Optional checks:

```powershell
$env:BUGTRACE_DOCKER_TEST="1"
.\.venv\Scripts\python -m pytest backend/tests/test_integrations.py::test_real_docker_verification -q
$env:BUGTRACE_OLLAMA_TEST="1"
$env:BUGTRACE_MODEL="qwen2.5-coder:3b"
.\.venv\Scripts\python -m pytest backend/tests/test_integrations.py::test_real_ollama_proposal -q
$env:BUGTRACE_GITHUB_TEST="1"
.\.venv\Scripts\python -m pytest backend/tests/test_integrations.py::test_real_commit_pin -q
```

With Docker and Ollama ready, run the complete live browser flow explicitly:

```powershell
$env:BUGTRACE_LIVE_E2E="1"
$env:BUGTRACE_MODEL="qwen2.5-coder:3b"
npm run test:e2e
```

The live browser check uses a real model and containers, follows SSE events,
inspects the patch and tests, approves patch export, and reloads the saved run.
It is skipped by default so normal UI tests do not require inference.

For reproducible measurements, stop the backend and run:

```powershell
.\.venv\Scripts\python scripts/evaluate.py --model qwen2.5-coder:3b --output benchmarks/results/my-experiment
```

Do not run this CLI experiment alongside another debugging job. Cases execute
sequentially to fit CPU/RAM limits. Every failed, invalid or verified outcome is
exported; a failed repair does not stop the remaining cases.

An opt-in check failing is a failure, not a skip. GitHub can return unauthenticated
rate-limit errors. Retry after reset; private credentials are not required/supported.

The application reads process environment variables; `.env.example` is a reference,
not automatically loaded. Example:

```powershell
$env:BUGTRACE_ORIGINS="http://localhost:3000,https://your-static-site.example"
$env:BUGTRACE_MODEL="qwen2.5-coder:3b"
```

Keep backend bound to loopback. Public HTTPS frontend access to loopback depends
on browser policy and local-network permission. Use the local frontend if blocked.
Do not disable browser/CORS/TLS protections.

Stop the engine before workspace cleanup:

```powershell
.\.venv\Scripts\python scripts/cleanup.py --older-than-days 7
```

Build output is `apps/web/out`; upload that folder to a static host. No backend
or models are included. All public routes work with the engine unavailable.
