# BugTrace implementation plan

Build a local-first monorepo: statically exported Next.js frontend, FastAPI service,
SQLite event/artifact storage, typed LangGraph workflow, local Ollama, and Docker-only
execution. No repository code runs on the host. Model output is untrusted.

1. Foundation: dependencies, configuration, application routes and test commands.
2. Demo: committed seeded source, patch and fixture; interactive artifact inspection.
3. Core: safe Git ingestion, AST/BM25 retrieval, patch restrictions, Docker runner.
4. Workflow: validated local model responses, bounded attempts, persisted stages.
5. API/UI: explicit loopback connection, token handshake, events and approval.
6. Evaluation: seven synthetic cases, strategy harness and honest metrics.
7. Hardening: input/path/command checks, cancellation, API and unit tests.
8. Delivery: production export, Windows instructions, limitations and status.

Static hosting uses /runs/?id=... for arbitrary local IDs; /runs/sample/ is exported.
Dynamic local run IDs cannot be prebuilt as arbitrary static path segments.

Risks: Docker absent on initial PATH; Ollama model availability unknown; Python 3.10
requires compatible dependency versions. Integration checks must report unavailable
services rather than claiming repairs. Dependency installation requires network.
