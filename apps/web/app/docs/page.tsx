const sections = [
  ["install", "Windows installation"],
  ["models", "Local model setup"],
  ["execution", "Docker & execution"],
  ["workflow", "Running an investigation"],
  ["security", "Security boundaries"],
  ["evaluation", "Evaluation methodology"],
  ["hosting", "Static hosting"],
  ["storage", "Storage & cleanup"],
  ["limits", "Limitations & troubleshooting"],
];
export default function Docs() {
  return (
    <div className="wrap page">
      <div className="page-heading">
        <div>
          <div className="eyebrow">DOCUMENTATION</div>
          <h1>Run it on your machine.</h1>
          <p>
            The website is static. The engine, models and repository tests stay
            local.
          </p>
        </div>
      </div>
      <div className="docs-layout">
        <aside className="docs-nav">
          {sections.map(([id, title]) => (
            <a key={id} href={"#" + id}>
              {title}
            </a>
          ))}
        </aside>
        <article className="docs-content">
          <section id="install">
            <h2>Windows installation</h2>
            <p>
              Use Windows 11, Python 3.10+, Node 22+ and Git. Run PowerShell
              from the repository root. The demo only needs the frontend.
            </p>
            <pre>
              {[
                "npm ci",
                "python -m venv .venv",
                '.\\.venv\\Scripts\\python -m pip install -e ".[dev]"',
                "npm run dev",
              ].join("\n")}
            </pre>
            <p>In a second terminal, start the engine bound to loopback:</p>
            <pre>
              {[
                ".\\.venv\\Scripts\\python -m uvicorn backend.app.main:app --host 127.0.0.1 --port 8000",
                "Invoke-RestMethod http://127.0.0.1:8000/api/v1/health",
              ].join("\n")}
            </pre>
            <p>
              Open http://localhost:3000/workspace and click “Connect local
              engine”. The health response supplies a per-process connection
              token. API schema: http://127.0.0.1:8000/openapi.json (requires
              that token).
            </p>
          </section>
          <section id="models">
            <h2>Local model setup</h2>
            <p>
              Install Ollama separately. Check installed models and explicitly
              download a small model if needed. Example only; compatibility and
              memory use vary.
            </p>
            <pre>
              {[
                "ollama list",
                "ollama pull qwen2.5-coder:1.5b",
                "ollama serve",
              ].join("\n")}
            </pre>
            <p>
              No model is downloaded during installation. A small quantized
              model may require roughly 1–3 GB of storage and several GB of RAM
              including context. On a 16 GB CPU machine, run one model and one
              test container at a time. Select an installed model in the
              workspace. Context, output-token and timeout controls are under
              model limits.
            </p>
          </section>
          <section id="execution">
            <h2>Docker & execution</h2>
            <p>
              Install Docker Desktop with WSL 2. Enable virtualization and start
              Docker. Build the trusted runner explicitly:
            </p>
            <pre>
              {[
                "docker build -t bugtrace-runner:local -f docker/runner.Dockerfile docker",
                "docker image inspect bugtrace-runner:local",
              ].join("\n")}
            </pre>
            <p>
              The build downloads Python and pytest. Repository execution has
              network disabled, 1 CPU, 512 MB memory, 64 processes, a read-only
              root filesystem, no Linux capabilities, a non-root user, bounded
              writable /tmp and a 60-second timeout. Only Python standard
              library and pytest dependencies are currently supported. The
              engine never installs repository dependencies or falls back to
              host execution.
            </p>
          </section>
          <section id="workflow">
            <h2>Running an investigation</h2>
            <ol>
              <li>Connect the engine and check Ollama and Docker readiness.</li>
              <li>
                Enter a public GitHub URL and branch, tag or commit. The exact
                SHA is recorded.
              </li>
              <li>
                Describe the bug, paste a stack trace, and select a failing
                pytest node.
              </li>
              <li>
                Inspect events, source ranges, hypotheses, patch attempts and
                test reports.
              </li>
              <li>
                Approve export after review, then apply the downloaded patch
                manually.
              </li>
            </ol>
            <p>
              Test commands accept file and node selectors without shell syntax
              or arbitrary flags. GitHub metadata and branches use its public
              API and may be rate limited. Issue text and logs can be pasted;
              automatic issue and CI ingestion is not implemented.
            </p>
          </section>
          <section id="security">
            <h2>Security boundaries</h2>
            <p>
              The engine validates public HTTPS GitHub URLs, inspects file modes
              before checkout, rejects symlinks and submodules, limits file
              count and size, and disables Git hooks. Model edits are restricted
              to source Python files, reject test changes and unsafe paths,
              require an exact unique old-text match and valid syntax, and have
              size limits. Remote repositories are never modified.
            </p>
            <p>
              Inference goes only to 127.0.0.1:11434. Host validation, known
              frontend origins and an in-memory token protect APIs. Source and
              issue text are untrusted model input. Docker is an additional
              boundary, not a guarantee against hostile code. A malicious
              repository can try to spoof test results; this tool is for
              developer-selected repositories, not hostile multi-tenant
              execution. Never expose the backend publicly.
            </p>
          </section>
          <section id="evaluation">
            <h2>Evaluation methodology</h2>
            <p>
              Seven cases cover boundaries, indexing, aggregation, null
              handling, validation, wrong calls and a regression trap. Each has
              a known source line, failing test and regression test. The
              ground-truth manifest is separate from model inputs.
            </p>
            <p>
              Minimal uses the first source symbol without retrieval ranking.
              Retrieval uses hybrid evidence in one proposal call. Diagnosis
              adds a separate evidence-validated hypothesis call. Full adds
              bounded repair feedback. All strategies use the same typed
              proposal and verification tests. Run saved experiments before
              drawing conclusions about their effectiveness.
            </p>
            <p>
              Recall@5/10, MRR and Top-1 divide by cases with ground truth;
              misses count as zero. Fix, regression, valid execution and
              inconclusive rates divide by all attempted cases. Median latency
              includes failures. Cost is unmeasured. No statistical significance
              or performance improvement is claimed.
            </p>
          </section>
          <section id="hosting">
            <h2>Static hosting</h2>
            <pre>
              {["npm run typecheck", "npm test", "npm run build"].join("\n")}
            </pre>
            <p>
              Deploy apps/web/out to a static host with directory routing. No
              engine is deployed. Arbitrary local run IDs use /runs/?id=…;
              /runs/sample/ exports the prepared case. Configure your production
              frontend origin explicitly:
            </p>
            <pre>
              {[
                '$env:BUGTRACE_ORIGINS="https://your-site.example,http://localhost:3000"',
                ".\\.venv\\Scripts\\python -m uvicorn backend.app.main:app --host 127.0.0.1 --port 8000",
              ].join("\n")}
            </pre>
            <p>
              HTTPS-to-loopback access depends on browser local-network
              permissions and policy. If blocked, use the local frontend. Do not
              weaken TLS, CORS or browser protections. Free hosts have quotas
              and do not execute AI workloads.
            </p>
          </section>
          <section id="storage">
            <h2>Storage & cleanup</h2>
            <p>
              SQLite and disposable workspaces are under Git-ignored .bugtrace.
              Interrupted jobs become inconclusive on restart; start a fresh
              run. Saved evidence and output may contain sensitive source. Stop
              the engine before cleaning:
            </p>
            <pre>
              {
                ".\\.venv\\Scripts\\python scripts/cleanup.py --older-than-days 7"
              }
            </pre>
            <p>
              Cleanup removes expired disposable workspace directories only.
              SQLite history and saved patch metadata remain available.
            </p>
          </section>
          <section id="limits">
            <h2>Limitations & troubleshooting</h2>
            <p>
              Docker is required for real test outcomes. The demo replays
              recorded local Ollama and Docker results without a backend. Ollama
              must be running and the model installed. Zero tests, skips,
              collection errors, changed test IDs or invalid reports cannot
              establish verification.
            </p>
            <p>
              Dependency-heavy projects, symlinks, submodules, non-Python
              languages, private repositories and arbitrary commands are
              unsupported. Cancellation takes effect between stages and during
              test execution; it cannot interrupt a current Git fetch or model
              request. Benchmark batches currently have no cancellation control.
              One job runs at a time.
            </p>
            <p>
              The project uses the MIT license. A source remote has not been
              configured, so no project repository link is invented. See README
              and docs/BUILD_STATUS.md for actual verification results and
              remaining work.
            </p>
          </section>
        </article>
      </div>
    </div>
  );
}
