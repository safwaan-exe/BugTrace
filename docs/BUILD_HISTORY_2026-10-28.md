# BugTrace build status — 28 October 2026

The application is implemented and locally buildable. Full live-repair acceptance
is **not complete**: Docker is unavailable, and the public GitHub integration
attempt was blocked by an unauthenticated API rate limit. No verified repair,
model success rate or benchmark improvement is claimed.

## Verified checks

| Check | Actual result |
| --- | --- |
| Backend suite | 45 passed, 3 opt-in integration checks skipped, 0 failed |
| Backend lint | Ruff passed for backend, scripts and trusted runner |
| Frontend suite | 7 passed, 0 failed, 0 skipped |
| TypeScript | Passed |
| Production static export | Passed; all primary routes plus /runs/sample and 404 |
| Edge/Playwright | 4 passed, 0 failed, 0 skipped |
| Local Ollama integration | 1 passed using installed qwen2.5-coder:3b; source citation and patch structure validated |
| npm audit | 0 vulnerabilities; saved in npm-audit.json |
| Public GitHub checkout integration | 1 attempted check failed: GitHub API returned HTTP 403 rate limit exceeded |
| Real Docker baseline/patch/regression | Not run: Docker absent from PATH; optional test explicitly skipped |

Backend warnings: upstream Starlette/AnyIO and LangGraph deprecation warnings.
Frontend runner emits an ESM-config warning; tests and type checks still pass.
The first local-model attempt emitted an invalid citation and failed validation.
After stricter citation instructions, repeated local-model smoke checks passed.
These isolated checks do not measure repair accuracy or test verification.

The 3 default integration skips are Docker, Ollama and external GitHub checks.
Ollama was separately opted in and passed. GitHub was separately opted in and
failed due to the external rate limit; that failure is not recast as a pass.

## Phase reports

### 0 — Inspection and plan

Empty Git workspace; Node 24.17, npm 11.13, Python 3.10.11, Git and Ollama present.
Docker absent. Added implementation plan, README and this status file. No prior
user code was overwritten. Initial dependency downloads hit sandbox DNS errors;
approved installation succeeded.

### 1 — Foundation

Added Next.js/TypeScript/Tailwind frontend, project-owned components using Radix,
Lucide icons, Recharts, Zod, FastAPI/Pydantic backend, scripts and lockfiles.
Next.js was updated to 16.4.3 after audit findings in the initial pin. Routes
install, type-check and export. Python dependencies are pinned in pyproject.toml
and requirements.lock.txt; npm ci uses package-lock.json.

### 2 — Frontend and prepared example

Landing, interactive demo, workspace, run details, evaluation lab and docs are
implemented. File selection, stages, diff review, evidence links, connection,
history, cancellation, export and benchmark filters are wired. The code viewer
is lightweight and read-only. Screenshots in docs/images were inspected at
desktop and mobile widths. A line-layout defect caught in screenshots was fixed
and given a browser assertion. Prepared outputs remain expected/unexecuted, not
prerecorded Docker results. A real recorded demo is blocked on Docker.

### 3 — Deterministic core

Added seven seeded cases, AST symbols/imports, BM25 and hybrid ranking, line-range
validation, Git URL/ref checks, tree inspection before checkout, exact SHA
recording, size limits, immutable-test patch restrictions, source-only diffs and
a trusted Docker runner. Tests cover retrieval, paths, checkout ordering,
symlink/submodule rejection and patch integrity. Real checkout and Docker
execution acceptance remain externally blocked as noted above.

### 4 — Local AI and graph

LangGraph persists stages and outcomes, uses validated local Ollama JSON, checks
citations, bounds context and patch attempts, and handles regression feedback.
Separate diagnosis and patch calls implement the structured strategy. Local
requests ignore proxy environment settings and tracing is disabled. The real
installed model emitted a valid source patch in the final smoke check. Graph
success/retry tests use mocked model/container outputs, not repair measurements.
Checkpoints support inspection; interrupted jobs become inconclusive and must
restart, rather than silently resuming processes.

### 5 — API and live UI

Implemented health/capability/models, repository validation, asynchronous runs,
authenticated fetch SSE, history, cancellation, export approval, artifacts and
benchmark APIs. SQLite schema version 1 persists data. CORS, Origin, Host and
per-process token guards are tested. Browser tests start real Uvicorn, connect
via the frontend and load history. End-to-end model + repository + Docker
repair cannot be exercised until execution infrastructure is available.

### 6 — Evaluation lab

The 7-case × 4-strategy harness records failures and successes. Minimal context,
retrieval, separate diagnosis and feedback support ablations. Metrics implement
Recall@5/10, MRR, Top-1, fix/regression/execution/inconclusive rates, median latency
and provider usage. Costs stay null. Filters, saved-result charts, case inspection
and JSONL export work. No real benchmark experiment or statistical comparison
has been completed without Docker.

### 7 — Hardening

Reviewed host processes, path traversal, Git modes, test collection and exit-code
consistency, immutable tests, restricted commands and container flags. Backend
suite passes 45 tests; resource enforcement inside Docker is not runtime-verified.
No host fallback exists. Docker does not guarantee protection from hostile code
or spoofed pytest reports; see SECURITY.md.

### 8 — Delivery preparation

Added Windows setup, architecture, security, benchmark and deployment docs;
PowerShell scripts; safe retention cleanup; static Netlify config; MIT license;
screenshots and dependency lockfiles. Production export passes. No deployment,
Git push, PR, credentials, private repository or model download was performed.
A source remote is not configured, so no invented source URL appears in the
website. Source changes remain reviewable; no Git commit was created automatically.

## Remaining limitations and concrete recovery

1. Install/start Docker Desktop with WSL 2. Build bugtrace-runner:local using
   WINDOWS_SETUP.md. Opt in to the Docker integration test, record baseline and
   candidate/regression reports, and replace the expected demo only with genuine
   recorded artifacts.
2. Retry public GitHub integration after its unauthenticated rate limit resets.
   Credentials and private repository support are intentionally absent.
3. Run the full seven-case strategy experiment with an installed local model;
   export results before making claims or plotting performance comparisons.
4. The runner supports standard-library + pytest projects only. Dependency
   images, automatic issue/CI ingestion, embeddings and hostile-code attestation
   are future work.
5. Cancellation interrupts tests; Git/model calls finish or time out before it
   takes effect. Benchmark batches currently have no cancellation control.
6. Arbitrary static run IDs use /runs/?id=...; only /runs/sample/ is prebuilt.
   HTTPS-to-loopback restrictions may require the local frontend. Do not weaken
   CORS/TLS or expose the engine.
7. No Python dependency security-audit service was run; npm audit's zero result
   applies only to the JavaScript tree at the recorded check.

The next required acceptance step is the Docker-backed synthetic repair test.
