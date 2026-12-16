# BugTrace

BugTrace investigates Python bugs, proposes small source patches, and runs tests
in Docker before a reviewer can approve patch export. The Next.js workspace
shows the source excerpts, diagnosis, patch, and test results. The FastAPI
engine runs LangGraph and Ollama locally.

**Start with the recorded demo.** Run `npm ci` and `npm run dev`, then open
[the demo](http://localhost:3000/demo/). You can review a real recorded Ollama
repair and its Docker test results without starting the engine.

![Recorded repair workspace with source, diagnosis, and patch](docs/images/demo-desktop.png)

```mermaid
flowchart LR
    A[Bug report and pinned repository] --> B[Retrieve Python source spans]
    B --> C[Ollama diagnosis and scoped edit]
    C --> D[Docker reproducer and regression tests]
    D -->|Failure feedback| C
    D -->|Pass| E[Review and approve patch export]
```

| Evaluation | Recorded result |
| --- | --- |
| Seeded end-to-end repair | A local Ollama patch passed its failing test and regression tests in Docker. |
| Held-out file localization | The default ranker found the target file at Top 1 on 5/6 and Top 5 on 6/6 SWE-bench Lite cases. The optional BM25 + FAISS ranker scored 3/6 and 5/6. [Results](benchmarks/results/2026-12-04-swe-lite-hybrid-held-out/results.json) |
| Paired upstream repair baseline | Pure BM25 and the default ranker each verified 0/3 pinned `more-itertools` cases with the same model, retry budget, and Docker runner. [Failure analysis](benchmarks/results/2026-12-04-ranker-repairs/REPORT.md) |
| Release repair replay | The updated pipeline verified **0/3 known cases and 0/2 fresh cases** with the default ranker. All five pinned `more-itertools` cases passed their buggy and fixed control checks. Two known cases reached Docker candidate verification. [Release report](benchmarks/results/2026-12-16-release-repairs/REPORT.md) |

The localization sample measures whether BugTrace finds the right file. The
repair benchmark measures whether its generated patch passes the reproducer and
regression tests. The Docker runner currently targets Python repositories whose
tests work with the standard library and pytest available in the runner image.

[Architecture](docs/ARCHITECTURE.md) · [Benchmark methodology](benchmarks/README.md) ·
[Live setup](docs/TESTING.md)

## Run locally (PowerShell)

Docker installed? Follow the [complete setup and testing guide](docs/TESTING.md),
including a real historical `more-itertools` bug and local model repair:

```powershell
.\scripts\setup.ps1 -BuildRunner
.\.venv\Scripts\python scripts/doctor.py
.\scripts\check.ps1 -Live -PublicCase
```

The last command checks the app and asks the model to repair a pinned upstream
failure. Failed repairs remain failures; all test evidence is saved locally.
Earlier model runs failed that real upstream case in both recorded configurations;
see the [results and limitations](benchmarks/results/2026-11-23-more-itertools/REPORT.md).
Use `check.ps1 -Live` to check the app and seeded live repair separately.
See [repair pipeline improvements](docs/REPAIR_IMPROVEMENTS.md) for the new
failure context, bounded correction retries, and held-out model comparison.
The [updated synthetic evaluation](benchmarks/results/2026-11-23-improved-synthetic/REPORT.md)
verified 18/28 attempts versus the original 19/28; it does not show an accuracy gain.
The [public model comparison](benchmarks/results/2026-11-23-public-comparison/REPORT.md)
also produced no verified repair under the tested limits; failed repairs,
timeouts, source controls and cached completion are documented separately.

Use Node 22+, Python 3.10+ and Git. Live debugging additionally needs Ollama and
Docker Desktop with a working Linux engine (WSL 2 on Windows). The public demo
and recorded benchmark explorer run with only the frontend.

```powershell
npm ci
python -m venv .venv
.\.venv\Scripts\python -m pip install -e ".[dev]"
npm run dev
```

Start the engine in another terminal:

```powershell
.\.venv\Scripts\python -m uvicorn backend.app.main:app --host 127.0.0.1 --port 8000
```

Open http://localhost:3000. The demo needs no backend. Connect explicitly in the
workspace, choose an installed Ollama model, and check Docker readiness.

```powershell
ollama list
# Optional explicit download; no models are installed automatically:
ollama pull qwen2.5-coder:1.5b
docker build -t bugtrace-runner:local -f docker/runner.Dockerfile docker
Invoke-RestMethod http://127.0.0.1:8000/api/v1/health
```

Only public GitHub Python/pytest repositories compatible with the runner are
supported. Tests never run on the host. No remote repository is modified.

## Inspect and evaluate

- `/demo`: source, evidence, hypothesis, diff and **prerecorded, real Docker test
  outcomes** from a local Ollama repair. It does not generate or execute code live.
- `/workspace`: input validation, explicit engine handshake, model readiness,
  real event stream, source, evidence, patch review and test reports.
- `/runs/?id=...`: persisted local run. `/runs/sample/` is statically exported.
- `/benchmarks`: seven synthetic cases, four strategies, saved results and JSONL
  export. Measurements and complete experiment configurations are saved under
  `benchmarks/results`; the lab labels bundled results separately from local runs.
- [Recorded benchmark report](benchmarks/results/2026-11-23-qwen2.5-coder-3b/REPORT.md):
  19/28 case/strategy attempts verified in one small synthetic experiment; failures
  and usage-accounting limitations are retained and documented.
- `/docs`: setup, security, deployment, limitations and troubleshooting.

## Checks and static deployment

```powershell
.\.venv\Scripts\python -m pytest -q
.\.venv\Scripts\python -m ruff check backend
npm test
npm run typecheck
npm run test:e2e
npm run build
```

Development and production builds explicitly use Webpack because the local
Turbopack/PostCSS worker failed during release verification. To check the actual
production export after building (PowerShell):

```powershell
$env:BUGTRACE_E2E_STATIC = '1'
npm run test:e2e -w apps/web -- public.spec.ts
Remove-Item Env:BUGTRACE_E2E_STATIC
```

This starts a loopback-only static server and local API for the public browser
scenarios. It does not run model inference or repository tests.

Deploy `apps/web/out` to static hosting with directory routing. The live engine
remains local. Free hosts have quotas and do not execute the debugging workload.
The backend CORS origin must be explicitly configured for a deployed frontend;
browser local-network policies can still require using the local frontend.

## Documentation

- [Windows setup and exact commands](docs/WINDOWS_SETUP.md)
- [Architecture and API behavior](docs/ARCHITECTURE.md)
- [Security boundaries](docs/SECURITY.md)
- [Benchmark methodology and denominators](benchmarks/README.md)
- [Implementation plan](docs/IMPLEMENTATION_PLAN.md)
- [Actual verification and outstanding work](docs/BUILD_STATUS.md)

To run the included case live, connect the engine in `/workspace`, select an
installed model, and click **Run included example**. This uses the real model,
graph and Docker pipeline through the same asynchronous run API. Built-in case
identifiers are allowlisted; the browser cannot supply local filesystem paths.

To reproduce the complete benchmark with the backend stopped:

```powershell
.\.venv\Scripts\python scripts/evaluate.py --model qwen2.5-coder:3b --output benchmarks/results/my-experiment
```

The command runs seven cases × four strategies sequentially, persists every
outcome and writes JSONL plus per-strategy summaries. The output directory must
be new. CPU-oriented defaults use 4096 context tokens and 1024 generated tokens;
all model settings are recorded. No model download or cloud fallback occurs.

FastAPI generates OpenAPI at `/openapi.json`; use the token returned by the
loopback `/api/v1/health` handshake in `X-BugTrace-Token`. Tokens are in-memory,
not embedded in frontend code. `.env.example` documents process environment
settings (not automatically loaded). Data stays under ignored `.bugtrace`.

Stop the engine before running `python scripts/cleanup.py --older-than-days 7`
with the virtual-environment Python. This removes expired disposable workspaces,
preserving SQLite history and patch artifacts. Review exported patches before
applying them to a persistent checkout. MIT licensed.
