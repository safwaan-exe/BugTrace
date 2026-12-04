"use client";
import { useState } from "react";
import Link from "next/link";
import { FileCode2, ArrowRight, Info, GitBranch } from "lucide-react";
import fixture from "@/lib/demo-fixture.json";
import { Code, Tabs } from "@/components/ui";
import { download } from "@/lib/api-client";
export default function Demo() {
  const [stage, setStage] = useState(fixture.stages[0]);
  const [file, setFile] = useState("logic.py");
  return (
    <div className="wide page">
      <div className="page-heading">
        <div>
          <div className="eyebrow">INTERACTIVE PRODUCT DEMO</div>
          <h1>An endpoint that went missing.</h1>
          <p>
            Explore a small Python bug, from the issue to the proposed repair.
          </p>
        </div>
        <span className="badge amber">Prerecorded run · not a live AI run</span>
      </div>
      <div className="notice">
        <Info size={18} />
        <span>
          {fixture.label}. These are saved results from the bundled Python
          example, not a fresh execution. Passing these tests does not prove
          general correctness.
        </span>
      </div>
      <Tabs items={fixture.stages} value={stage} onChange={setStage} />
      <div className="workspace-grid">
        <aside className="panel">
          <div className="pane-title">
            Repository <GitBranch size={15} />
          </div>
          <div className="pad">
            <small>examples/seeded-python-bugs</small>
            {["logic.py", "tests/test_logic.py"].map((p) => (
              <button
                className={"file " + (file === p ? "active" : "")}
                onClick={() => setFile(p)}
                key={p}
              >
                <FileCode2 size={16} />
                {p}
              </button>
            ))}
            <hr />
            <div className="label">BUG REPORT</div>
            <p>{fixture.issue}.</p>
            <div className="label">FAILING TEST</div>
            <code>test_failure</code>
            <p>
              Expected: [1, 2, 3]
              <br />
              Actual from source: [1, 2]
            </p>
          </div>
        </aside>
        <section className="panel editor">
          <div className="pane-title">
            {stage === "Patch review" ? "Candidate patch" : file}
            <span>Python</span>
          </div>
          {stage === "Patch review" ? (
            <>
              <Code text={fixture.patch} diff />
              <div className="pad">
                <h3>Change rationale</h3>
                <p>
                  Increment the exclusive stop so the returned values match the
                  inclusive contract. The original checkout and test assertions
                  stay unchanged.
                </p>
                <div className="label">VERIFICATION PLAN</div>
                <p>
                  Re-run test_failure for the missing endpoint, then check that
                  a reversed range still returns an empty list.
                </p>
                <button
                  className="button small"
                  onClick={() => setStage("Recorded verification")}
                >
                  Inspect recorded test outcomes
                </button>
              </div>
            </>
          ) : stage === "Recorded verification" ? (
            <div className="pad">
              <h2>Recorded verification</h2>
              <p>{fixture.expected_before}</p>
              <p>{fixture.expected_after}</p>
              <div className="notice">
                Real Docker execution · {fixture.recording.model} ·{" "}
                {fixture.recording.duration.toFixed(1)} seconds. The original
                test collection stayed unchanged.
              </div>
              {(["baseline", "verification", "regression"] as const).map(
                (name) => (
                  <details key={name}>
                    <summary>
                      {name}: exit {fixture.recording[name].exit_code} ·{" "}
                      {fixture.recording[name].report.passed} passed /{" "}
                      {fixture.recording[name].report.failed} failed
                    </summary>
                    <Code text={fixture.recording[name].log} />
                  </details>
                ),
              )}
              <details>
                <summary>Test source</summary>
                <Code text={fixture.test} />
              </details>
              <details>
                <summary>Recorded environment & revision</summary>
                <pre className="json">
                  {JSON.stringify(
                    {
                      revision: fixture.recording.revision,
                      image: fixture.recording.image_id,
                      config: fixture.recording.config,
                      created_at: fixture.recording.created_at,
                    },
                    null,
                    2,
                  )}
                </pre>
              </details>
              <button
                className="button small"
                onClick={() =>
                  download(
                    "bugtrace-recorded-demo.json",
                    JSON.stringify(fixture, null, 2),
                  )
                }
              >
                Download recorded artifacts
              </button>
            </div>
          ) : (
            <>
              <Code
                text={file === "logic.py" ? fixture.source : fixture.test}
              />
              <div className="pad">
                <h3>{stage}</h3>
                <p>
                  {stage === "Diagnosis"
                    ? fixture.hypothesis
                    : stage === "Retrieved source"
                      ? "Exact symbol and path evidence localize inclusive_range to logic.py, lines 1–2."
                      : fixture.issue}
                </p>
              </div>
            </>
          )}
        </section>
        <aside className="panel">
          <div className="pane-title">Evidence & decisions</div>
          <div className="pad">
            <span className="badge">Ground-truth fixture</span>
            <h3>Exclusive upper bound</h3>
            <p>{fixture.hypothesis}</p>
            <button
              className="reference"
              onClick={() => {
                setFile("logic.py");
                setStage("Retrieved source");
              }}
            >
              logic.py : 1–2
            </button>
            <hr />
            <div className="label">MISSING EVIDENCE</div>
            <p>
              Behavior outside the included tests remains unverified. Model
              confidence is not treated as a calibrated probability.
            </p>
            <div className="label">INSPECTION STAGES</div>
            <ol className="timeline">
              {fixture.stages.map((s, i) => (
                <li key={s}>
                  <button
                    onClick={() => setStage(s)}
                    aria-current={s === stage ? "step" : undefined}
                  >
                    <span>{i + 1}</span>
                    {s}
                  </button>
                </li>
              ))}
            </ol>
            <details>
              <summary>Recorded workflow timeline</summary>
              <ol className="timeline">
                {fixture.recording.events.map((event) => (
                  <li key={event.id}>
                    <span>
                      {event.stage.replaceAll("_", " ")} · {event.status}
                      {"duration" in event
                        ? ` · ${Number(event.duration).toFixed(2)}s`
                        : ""}
                    </span>
                  </li>
                ))}
              </ol>
            </details>
          </div>
        </aside>
      </div>
      <div className="actions end">
        <Link className="button primary" href="/workspace">
          Try your repository locally <ArrowRight size={16} />
        </Link>
      </div>
    </div>
  );
}
