# Architecture

```mermaid
flowchart LR
  UI[Static Next.js UI] -->|explicit loopback handshake| API[FastAPI + token/origin guard]
  API --> Graph[LangGraph workflow]
  Graph --> Git[Public Git checkout + exact SHA]
  Graph --> AST[AST + hybrid retrieval]
  AST --> LLM[Local Ollama]
  LLM --> Patch[Validated source edits]
  Patch --> Docker[Network-disabled Docker verification]
  Graph --> DB[Local SQLite events and artifacts]
  Docker --> DB
  DB --> UI
  Patch -->|review and approve export| User[User applies patch manually]
```

Next.js statically exports the public website. React explicitly connects to the
loopback FastAPI engine; it never connects on page load. A per-process token and
configured origins protect the local API. Fetch-based SSE carries authenticated
workflow events. Static arbitrary run links use /runs/?id=...; /runs/sample/ is
pre-rendered, because static export cannot enumerate future local IDs.

The engine admits one job at a time. SQLite schema version 1 stores run snapshots,
append-only events, benchmark results and structured artifacts. Startup marks
interrupted jobs inconclusive; unsafe automatic resume is deliberately disabled.
LangGraph stages prepare the exact checkout, reproduce failure, index/retrieve,
diagnose/patch and verify. Per-stage events and artifacts are checkpoints for
inspection, not resumable process state. Each repair attempt copies the original.

Allowlisted `builtin://<case-id>` references run bundled synthetic examples through
the same asynchronous API and graph. The frontend has a Run included example
action. References cannot select host filesystem paths; test execution remains
Docker-only. Built-in revisions are content fingerprints, explicitly prefixed
synthetic, rather than invented Git commit SHAs.

Python AST extracts imports, classes, functions and methods with line ranges.
Retrieval prioritizes traceback locations, complete symbol identifiers and paths,
then uses BM25 and test-name signals. Substrings do not count as exact symbols.
Ollama receives bounded retrieved context, the reproduced assertion/traceback,
and previous-edit feedback, and emits a validated Pydantic Proposal. One shared
structured-response correction is allowed per generation; explicit truncation
can expand output/context within fixed caps. Every call records its actual limits
and usage. Edits use
exact old/new text and export as unified diffs. Evidence must be contained in
the retrieved ranges. No hidden chain-of-thought is stored.

The trusted Docker image has only Python and pytest; no repository setup scripts
or dependency installers run. A pytest plugin emits collected node IDs and
outcomes. Baseline must fail validly, candidate must pass the same collected
nodes, regression suite must pass validly, and tests/configuration must retain
their hashes. Every final outcome is explicit, including missing infrastructure.

Known gaps: no embeddings, private GitHub auth, automatic CI/issue download,
dependency environment builder, resumable worker or hostile-code-proof result
attestation. Real container-backed measurements and their experiment settings
are saved under benchmarks/results. The static public UI labels prerecorded
measurements separately from saved results loaded from the local engine.
See BUILD_STATUS for the latest verified checks and limits.
See [repair improvements](REPAIR_IMPROVEMENTS.md) for retry bounds and evaluation commands.
