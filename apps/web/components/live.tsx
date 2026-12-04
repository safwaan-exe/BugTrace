"use client";
import { useCallback, useEffect, useState } from "react";
import Link from "next/link";
import {
  Plug,
  Unplug,
  Play,
  FileCode2,
  Search,
  Info,
  Download,
  Square,
  RefreshCw,
} from "lucide-react";
import {
  api,
  connect,
  disconnect,
  download,
  streamEvents,
  type Run,
  type Event,
} from "@/lib/api-client";
import { repositorySchema } from "@/lib/schemas";
import { Code, Tabs } from "./ui";
import { modelUsage } from "@/lib/metrics";

type Capability = {
  execution: boolean;
  model: { available: boolean; models: string[] };
  default_model: string;
  defaults?: {
    context: number;
    max_tokens: number;
    timeout: number;
    attempts: number;
  };
};
export function Connection({
  onConnect,
}: {
  onConnect: (cap: Capability | null) => void;
}) {
  const [status, setStatus] = useState("initializing");
  const [error, setError] = useState("");
  // The static HTML must not offer a clickable button before React attaches its handler.
  useEffect(() => setStatus("disconnected"), []);
  async function toggle() {
    if (status === "connected") {
      disconnect();
      setStatus("disconnected");
      onConnect(null);
      return;
    }
    setStatus("connecting");
    setError("");
    try {
      await connect();
      const cap = await api<Capability>("/capabilities");
      onConnect(cap);
      setStatus("connected");
    } catch (e) {
      setError(String(e));
      setStatus("disconnected");
    }
  }
  return (
    <div className="connection">
      <div>
        <span
          className={"dot " + (status === "connected" ? "green" : "gray")}
        />
        <strong>Local engine</strong>
        <span>{status}</span>
      </div>
      <button
        className="button small"
        onClick={toggle}
          disabled={status === "initializing" || status === "connecting"}
      >
        {status === "connected" ? <Unplug size={15} /> : <Plug size={15} />}{" "}
        {status === "connected" ? "Disconnect" : "Connect local engine"}
      </button>
      {error && (
        <p role="alert" className="error">
          {error} · Start the backend at 127.0.0.1:8000. See{" "}
          <Link href="/docs">setup</Link>.
        </p>
      )}
    </div>
  );
}
export function RunView({
  run,
  onRefresh,
}: {
  run: Run;
  onRefresh?: () => void;
}) {
  const [tab, setTab] = useState("Source");
  const [selected, setSelected] = useState(0);
  const [error, setError] = useState("");
  const [search, setSearch] = useState("");
  const usage = modelUsage([run]);
  async function exportPatch() {
    try {
      await api(`/runs/${run.id}/approve`, { method: "POST" });
      const result = await api<{ patch: string }>(`/runs/${run.id}/artifacts`);
      download("bugtrace-" + run.id + ".patch", result.patch);
      onRefresh?.();
    } catch (e) {
      setError(String(e));
    }
  }
  async function cancel() {
    try {
      await api(`/runs/${run.id}/cancel`, { method: "POST" });
      onRefresh?.();
    } catch (e) {
      setError(String(e));
    }
  }
  const evidence = run.retrieval[selected];
  return (
    <>
      <div className="run-bar">
        <span
          className={"badge " + (run.status === "verified" ? "success" : "")}
        >
          {run.status}
        </span>
        <code>{run.category || "WORKFLOW RUNNING"}</code>
        <span>
          {run.duration?.toFixed(1)}{" "}
          {run.duration !== undefined ? "seconds" : ""}
        </span>
        {run.status === "running" ? (
          <button className="button small" onClick={cancel}>
            <Square size={13} /> Cancel run
          </button>
        ) : (
          run.patch && (
            <button className="button small" onClick={exportPatch}>
              <Download size={14} /> Approve & export patch
            </button>
          )
        )}
      </div>
      {error && (
        <p className="error" role="alert">
          {error}
        </p>
      )}
      {run.message && (
        <div className="notice">
          <Info size={18} />
          {run.message}
        </div>
      )}
      <div className="workspace-grid">
        <aside className="panel">
          <div className="pane-title">Retrieved code</div>
          <div className="pad">
            <label className="search">
              <Search size={15} />
              <input
                aria-label="Filter retrieved files"
                placeholder="Filter files…"
                value={search}
                onChange={(e) => setSearch(e.target.value)}
              />
            </label>
            {run.retrieval.map(
              (r, i) =>
                r.path.includes(search) && (
                  <button
                    key={i}
                    className={"file " + (selected === i ? "active" : "")}
                    onClick={() => {
                      setSelected(i);
                      setTab("Source");
                    }}
                  >
                    <FileCode2 size={15} />
                    <span>
                      {r.path}
                      <small>
                        {r.symbol} · {r.start}–{r.end}
                      </small>
                    </span>
                  </button>
                ),
            )}
            {!run.retrieval.length && (
              <p className="muted">
                Source evidence appears after repository indexing.
              </p>
            )}
            <hr />
            <div className="label">PINNED REVISION</div>
            <code className="break">{run.commit || "Not pinned yet"}</code>
            <details>
              <summary>Run configuration</summary>
              <pre className="json">{JSON.stringify(run.config, null, 2)}</pre>
            </details>
          </div>
        </aside>
        <section className="panel editor">
          <Tabs
            items={["Source", "Patch", "Tests", "Timeline"]}
            value={tab}
            onChange={setTab}
          />
          {tab === "Source" ? (
            evidence ? (
              <>
                <div className="pane-title">
                  {evidence.path}:{evidence.start}–{evidence.end}
                </div>
                <Code text={evidence.source || ""} />
                <p className="pad muted">
                  {evidence.method} · score {evidence.score}
                </p>
              </>
            ) : (
              <div className="empty">
                <Search />
                <h3>Waiting for evidence</h3>
                <p>
                  Repository sources will appear here as the workflow
                  progresses.
                </p>
              </div>
            )
          ) : tab === "Patch" ? (
            run.patch ? (
              <Code text={run.patch} diff />
            ) : (
              <div className="empty">No patch generated.</div>
            )
          ) : tab === "Tests" ? (
            <div className="pad">
              {(["baseline", "verification", "regression"] as const).map(
                (k) => (
                  <details key={k} open>
                    <summary>
                      {k} ·{" "}
                      {run[k]
                        ? `exit ${run[k]?.exit_code} · ${run[k]?.valid ? "valid execution" : "inconclusive"}`
                        : "not executed"}
                    </summary>
                    {run[k] && <Code text={run[k]!.log} />}
                  </details>
                ),
              )}
            </div>
          ) : (
            <ol className="timeline pad">
              {run.events?.map((e) => (
                <li key={e.id}>
                  <span className="event-stage">
                    {e.stage.replaceAll("_", " ")}
                  </span>
                  <span className="badge">{e.status}</span>
                  <small>{e.duration?.toFixed(2)}s</small>
                </li>
              ))}
              {!run.events?.length && <p>No events yet.</p>}
            </ol>
          )}
        </section>
        <aside className="panel">
          <div className="pane-title">Diagnosis</div>
          <div className="pad">
            {run.hypotheses.map((h, i) => (
              <article className="hypothesis" key={i}>
                <span className="label">HYPOTHESIS {i + 1}</span>
                <h3>{h.title}</h3>
                <p>{h.explanation}</p>
                {h.evidence.map((e, j) => (
                  <button
                    key={j}
                    className="reference"
                    onClick={() => {
                      const n = run.retrieval.findIndex(
                        (r) =>
                          r.path === e.path &&
                          r.start <= e.start &&
                          r.end >= e.end,
                      );
                      setSelected(Math.max(0, n));
                      setTab("Source");
                    }}
                  >
                    {e.path}:{e.start}–{e.end}
                  </button>
                ))}
                <details>
                  <summary>Missing evidence & alternatives</summary>
                  <p>{h.missing_evidence}</p>
                  {h.alternatives.map((a) => (
                    <p key={a}>{a}</p>
                  ))}
                </details>
              </article>
            ))}
            {!run.hypotheses.length && (
              <p className="muted">
                Validated model hypotheses appear here. No unsupported
                confidence scores.
              </p>
            )}
            <hr />
            <div className="label">ATTEMPTS & MODEL USAGE</div>
            <p>
              {run.attempts?.length || 0} patch attempts ·{" "}
              {usage.callsComplete ? usage.calls : "unknown"} model calls
            </p>
            {run.model_calls?.map((m, i) => (
              <small key={i}>
                Call {i + 1}: {m.input_tokens ?? "unknown"} input /{" "}
                {m.output_tokens ?? "unknown"} output tokens
                <br />
              </small>
            ))}
            <p className="muted">
              Passing tests establishes success under those tests. Review
              changes before applying them.
            </p>
          </div>
        </aside>
      </div>
    </>
  );
}
export default function Workspace({ detail = false }: { detail?: boolean }) {
  const [cap, setCap] = useState<Capability | null>(null);
  const [run, setRun] = useState<Run | null>(null);
  const [history, setHistory] = useState<Run[]>([]);
  const [error, setError] = useState("");
  const [pending, setPending] = useState(false);
  const [model, setModel] = useState("");
  const [url, setUrl] = useState("");
  const [issue, setIssue] = useState("");
  const [ref, setRef] = useState("HEAD");
  const [trace, setTrace] = useState("");
  const [command, setCommand] = useState("python -m pytest tests");
  const [context, setContext] = useState(4096);
  const [timeout, setTimeoutValue] = useState(180);
  const [tokens, setTokens] = useState(1024);
  const [branches, setBranches] = useState<string[]>([]);
  const refresh = useCallback(async () => {
    if (!cap) return;
    try {
      setHistory(await api<Run[]>("/history"));
      if (run) setRun(await api<Run>(`/runs/${run.id}`));
    } catch (e) {
      setError(String(e));
    }
  }, [cap, run]);
  async function connected(c: Capability | null) {
    setCap(c);
    if (c) {
      setModel(c.default_model || c.model.models[0] || "");
      setContext(c.defaults?.context ?? 4096);
      setTokens(c.defaults?.max_tokens ?? 1024);
      setTimeoutValue(c.defaults?.timeout ?? 180);
      try {
        setHistory(await api<Run[]>("/history"));
        const id = new URLSearchParams(window.location.search).get("id");
        if (id) setRun(await api<Run>(`/runs/${encodeURIComponent(id)}`));
      } catch (e) {
        setError(String(e));
      }
    }
  }
  useEffect(() => {
    if (!run || run.status !== "running" || !cap) return;
    const controller = new AbortController();
    const id = run.id;
    streamEvents(
      id,
      (event: Event) => {
        setRun((r) =>
          r
            ? {
                ...r,
                events: [
                  ...(r.events || []).filter((e) => e.id !== event.id),
                  event,
                ],
              }
            : r,
        );
        if (event.stage === "finalize" || event.status === "complete")
          api<Run>(`/runs/${id}`)
            .then((snapshot) => {
              if (!controller.signal.aborted)
                setRun((current) =>
                  current?.id === id &&
                  !(
                    current.status !== "running" &&
                    snapshot.status === "running"
                  )
                    ? snapshot
                    : current,
                );
            })
            .catch((e) => setError(String(e)));
      },
      controller.signal,
    )
      .then(async () => {
        // A terminal snapshot closes the small race between persisted status and the final SSE event.
        if (!controller.signal.aborted) {
          const snapshot = await api<Run>(`/runs/${id}`, {
            signal: controller.signal,
          });
          if (!controller.signal.aborted)
            setRun((current) => (current?.id === id ? snapshot : current));
        }
      })
      .catch((e) => {
        if (!controller.signal.aborted) setError(String(e));
      });
    return () => controller.abort();
  }, [run?.id, run?.status, cap]);
  async function start(e: React.FormEvent) {
    e.preventDefault();
    setError("");
    if (!repositorySchema.safeParse(url).success) {
      setError("Enter a public https://github.com/owner/repository URL.");
      return;
    }
    setPending(true);
    try {
      const result = await api<Run>("/runs", {
        method: "POST",
        body: JSON.stringify({
          url,
          ref,
          issue,
          stack_trace: trace,
          test_command: command,
          model,
          context,
          timeout,
          max_tokens: tokens,
        }),
      });
      setRun(result);
      window.history.replaceState(null, "", `?id=${result.id}`);
    } catch (e) {
      setError(String(e));
    } finally {
      setPending(false);
    }
  }
  async function validate() {
    setError("");
    try {
      const meta = await api<{ branches: string[]; name: string }>(
        "/repositories/validate",
        { method: "POST", body: JSON.stringify({ url, ref }) },
      );
      setBranches(meta.branches);
    } catch (e) {
      setError(String(e));
    }
  }
  async function startSeeded() {
    setError("");
    setPending(true);
    try {
      const result = await api<Run>("/runs", {
        method: "POST",
        body: JSON.stringify({
          url: "builtin://boundary",
          ref: "HEAD",
          model,
          context,
          timeout,
          max_tokens: tokens,
          issue:
            "inclusive_range must include the end value. inclusive_range(1,3) should return [1,2,3].",
          test_command: "python -m pytest tests/test_logic.py::test_failure",
        }),
      });
      setRun(result);
      window.history.replaceState(null, "", `?id=${result.id}`);
    } catch (e) {
      setError(String(e));
    } finally {
      setPending(false);
    }
  }
  return (
    <div className="wide page">
      <div className="page-heading">
        <div>
          <div className="eyebrow">YOUR LOCAL DEBUGGING ENGINE</div>
          <h1>{detail ? "Run details" : "Debugging workspace"}</h1>
          <p>
            Pin a repository. Investigate the evidence. Review a tested repair.
          </p>
        </div>
        <Link href="/demo" className="text-link">
          Explore sample case →
        </Link>
      </div>
      <Connection onConnect={connected} />
      {!cap && (
        <div className="notice">
          <Info size={18} />
          Connect explicitly to your loopback engine. The demo remains available
          without Python, Ollama or Docker.
        </div>
      )}
      {cap && (
        <div className="readiness">
          <span className="badge">
            Ollama {cap.model.available ? "online" : "unavailable"}
          </span>
          <span className={"badge " + (!cap.execution ? "amber" : "success")}>
            Docker runner{" "}
            {cap.execution ? "ready" : "unavailable — execution disabled"}
          </span>
        </div>
      )}
      {!detail && (
        <form className="panel run-form" onSubmit={start}>
          <div
            className="form-bottom"
            style={{ marginTop: 0, marginBottom: 20 }}
          >
            <small>
              First run? Debug the included Python example with your real local
              model and Docker.
            </small>
            <button
              type="button"
              className="button"
              onClick={startSeeded}
              disabled={
                !cap?.execution ||
                !model ||
                pending ||
                run?.status === "running"
              }
            >
              Run included example
            </button>
          </div>
          <div className="form-grid">
            <label>
              Public GitHub repository
              <input
                required
                placeholder="https://github.com/owner/repository"
                value={url}
                onChange={(e) => setUrl(e.target.value)}
              />
            </label>
            <label>
              Branch, tag or commit
              <input
                required
                value={ref}
                list="branches"
                onChange={(e) => setRef(e.target.value)}
              />
              <datalist id="branches">
                {branches.map((b) => (
                  <option key={b} value={b} />
                ))}
              </datalist>
            </label>
            <button
              type="button"
              className="button align-end"
              onClick={validate}
              disabled={!cap || !url}
            >
              Check repository
            </button>
            <label className="span-2">
              Bug report
              <textarea
                required
                minLength={10}
                placeholder="What failed, and what should have happened?"
                value={issue}
                onChange={(e) => setIssue(e.target.value)}
              />
            </label>
            <label>
              Installed local model
              <select
                value={model}
                onChange={(e) => setModel(e.target.value)}
                required
              >
                <option value="">Select an installed model</option>
                {cap?.model.models.map((m) => (
                  <option key={m}>{m}</option>
                ))}
              </select>
              <small>No models are downloaded automatically.</small>
            </label>
          </div>
          <details>
            <summary>Test command, stack trace & model limits</summary>
            <div className="form-grid">
              <label className="span-2">
                Failing test command
                <input
                  value={command}
                  onChange={(e) => setCommand(e.target.value)}
                />
                <small>
                  Only python -m pytest tests[/file.py][::test_name]. No shell
                  commands.
                </small>
              </label>
              <label>
                Context tokens
                <input
                  type="number"
                  min={1024}
                  max={32768}
                  value={context}
                  onChange={(e) => setContext(+e.target.value)}
                />
              </label>
              <label>
                Generation timeout (seconds)
                <input
                  type="number"
                  min={5}
                  max={600}
                  value={timeout}
                  onChange={(e) => setTimeoutValue(+e.target.value)}
                />
              </label>
              <label>
                Maximum generated tokens
                <input
                  type="number"
                  min={128}
                  max={8192}
                  value={tokens}
                  onChange={(e) => setTokens(+e.target.value)}
                />
              </label>
              <label className="span-2">
                Stack trace
                <textarea
                  value={trace}
                  onChange={(e) => setTrace(e.target.value)}
                />
              </label>
            </div>
          </details>
          <div className="form-bottom">
            <small>
              One active job at a time. Repository execution requires Docker.
            </small>
            <button
              className="button primary"
              disabled={
                !cap ||
                !cap.execution ||
                !model ||
                pending ||
                run?.status === "running"
              }
            >
              <Play size={15} />
              {pending ? "Submitting…" : "Start debugging run"}
            </button>
          </div>
        </form>
      )}
      {error && (
        <p className="error" role="alert">
          {error}
        </p>
      )}
      {run ? (
        <RunView run={run} onRefresh={refresh} />
      ) : (
        <div className="panel empty">
          <FileCode2 size={32} />
          <h2>
            {detail
              ? "Connect to load a saved run"
              : "Your next investigation starts here."}
          </h2>
          <p>
            Run evidence, source, patches and test logs will appear in this
            workspace.
          </p>
        </div>
      )}
      <section className="panel recent">
        <div className="pane-title">
          Recent local runs{" "}
          <button
            className="icon-button"
            aria-label="Refresh recent runs"
            disabled={!cap}
            onClick={refresh}
          >
            <RefreshCw size={16} />
          </button>
        </div>
        {history.length ? (
          <div className="run-list">
            {history.map((r) => (
              <button
                key={r.id}
                onClick={async () => {
                  setRun(await api<Run>(`/runs/${r.id}`));
                  window.history.replaceState(null, "", `?id=${r.id}`);
                }}
              >
                <code>{r.id.slice(0, 8)}</code>
                <span>{String(r.config.url)}</span>
                <span className="badge">{r.status}</span>
              </button>
            ))}
          </div>
        ) : (
          <p className="pad muted">
            No saved runs loaded. Connect to the engine to view local history.
          </p>
        )}
      </section>
    </div>
  );
}
