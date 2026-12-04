# Contributing to BugTrace

Follow the Windows setup guide or create an equivalent Python virtual environment
on Linux/macOS. Use Node 22+ and Python 3.10+. Install frontend packages with
`npm ci` and backend packages with `python -m pip install -e ".[dev]"`.

Run `python -m pytest -q`, `python -m ruff check backend scripts docker/runner.py`,
`npm test`, `npm run typecheck`, and `npm run build` before proposing changes.
Use `python -m ruff format backend scripts docker/runner.py` and the installed
Prettier for formatting. CI runs backend checks, Docker integration probes and a
static frontend build; GitHub-hosted execution has not occurred before upload.

Run repository fixtures only through the restricted Docker runner. Do not run
the intentionally failing fixture suites directly on the host. Set
`BUGTRACE_DOCKER_TEST=1` to opt in to real container tests. Local-model and network
integration checks are separately opt-in; their skipped status must be reported.
The full live browser test also needs `BUGTRACE_LIVE_E2E=1` and an installed
`BUGTRACE_MODEL`; it uses actual inference and container execution.

Keep tests and the benchmark harness immutable during repair. Never commit
credentials, model weights, repository workspaces or generated local databases.
Only reviewed synthetic source, logs and recorded measurements belong under
benchmarks/results. Do not manually type performance values into charts.

When changing fixtures, regenerate the source with scripts/create_fixtures.py.
An existing recording is preserved when its source/tests/patch are unchanged;
otherwise record a new real run before repackaging. Preserve failed experiment
rows, document denominators and configurations, and avoid accuracy claims based
on this small synthetic suite.
