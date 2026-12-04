import Link from "next/link";
import {
  ArrowRight,
  GitBranch,
  ScanSearch,
  ShieldCheck,
  FlaskConical,
  Cpu,
  FileCode2,
  Check,
  ArrowUpRight,
} from "lucide-react";
import { Code } from "@/components/ui";
import fixture from "@/lib/demo-fixture.json";
export default function Home() {
  return (
    <>
      <section className="hero wrap">
        <div className="eyebrow">
          <span className="dot" /> THE DEBUGGING WORKSPACE, WITH EVIDENCE
        </div>
        <h1>
          Find the cause.
          <br />
          <em>Verify the fix.</em>
        </h1>
        <p className="hero-copy">
          From a failing test to an inspectable repair.
          <br />
          Trace the evidence, review the patch, and test it locally.
        </p>
        <div className="actions">
          <Link className="button primary" href="/demo">
            Explore the demo <ArrowRight size={17} />
          </Link>
          <Link className="button" href="/docs">
            Set up locally <ArrowUpRight size={16} />
          </Link>
        </div>
        <div className="hero-notes">
          <span>
            <Check size={14} /> Local Ollama inference
          </span>
          <span>
            <Check size={14} /> No paid APIs required
          </span>
          <span>
            <Check size={14} /> Python repositories
          </span>
        </div>
      </section>
      <section className="wrap preview">
        <div className="preview-top">
          <span>
            <span className="dot" /> BugTrace / inclusive-range
          </span>
          <span className="badge">RECORDED EXAMPLE</span>
        </div>
        <div className="preview-grid">
          <aside>
            <div className="label">REPOSITORY</div>
            <p>
              <GitBranch size={15} /> seeded-python-bugs
            </p>
            <div className="file active">
              <FileCode2 size={15} /> logic.py
            </div>
            <div className="file">
              <FileCode2 size={15} /> tests/test_logic.py
            </div>
            <div className="preview-issue">
              <div className="label">THE ISSUE</div>
              <p>Inclusive range omits the final boundary.</p>
              <span className="badge amber">Recorded baseline failure</span>
            </div>
          </aside>
          <div>
            <div className="pane-title">
              logic.py <span>Proposed patch</span>
            </div>
            <Code text={fixture.patch} diff />
            <div className="preview-bottom">
              <ScanSearch size={17} />
              <span>Evidence points to the stop argument on line 2.</span>
              <Link href="/demo">
                Inspect case <ArrowRight size={14} />
              </Link>
            </div>
          </div>
          <aside className="evidence">
            <div className="label">ROOT-CAUSE HYPOTHESIS</div>
            <h3>
              An exclusive stop.
              <br />
              An inclusive contract.
            </h3>
            <p>
              Python’s range excludes its endpoint. The function’s expected
              behavior includes it.
            </p>
            <div className="reference">logic.py : 1–2</div>
            <small>
              Recorded local model repair. Passed the included failing and
              regression tests in Docker.
            </small>
          </aside>
        </div>
      </section>
      <section className="wrap section">
        <div className="section-heading">
          <div>
            <div className="eyebrow">A TRACEABLE WORKFLOW</div>
            <h2>Every fix has a paper trail.</h2>
          </div>
          <p>
            Inspect what the engine found, why it proposed a change, and what
            the tests actually established.
          </p>
        </div>
        <div className="steps">
          {[
            [
              GitBranch,
              "01",
              "Pin the repository",
              "Analyze a specific revision in a disposable workspace.",
            ],
            [
              ScanSearch,
              "02",
              "Follow the evidence",
              "Retrieve Python symbols, stack frames and relevant tests.",
            ],
            [
              FileCode2,
              "03",
              "Review the patch",
              "Inspect a minimal source change with validated references.",
            ],
            [
              FlaskConical,
              "04",
              "Verify the outcome",
              "Reproduce failures and check regressions inside Docker.",
            ],
          ].map(([Icon, n, title, copy]) => {
            const I = Icon as typeof GitBranch;
            return (
              <article key={String(n)}>
                <div className="step-top">
                  <I size={23} />
                  <span>{String(n)}</span>
                </div>
                <h3>{String(title)}</h3>
                <p>{String(copy)}</p>
              </article>
            );
          })}
        </div>
      </section>
      <section className="tint">
        <div className="wrap section split">
          <div>
            <div className="eyebrow">EVALUATION BEFORE CLAIMS</div>
            <h2>
              Show the work.
              <br />
              Measure the outcome.
            </h2>
            <p>
              Compare context, retrieval, diagnosis and test-guided strategies
              against the same seeded bugs. Saved experiments power the
              evaluation lab.
            </p>
            <Link className="text-link" href="/benchmarks">
              Explore the evaluation lab <ArrowRight size={16} />
            </Link>
          </div>
          <div className="principles">
            <article>
              <FlaskConical />
              <div>
                <h3>Reproducible cases</h3>
                <p>
                  Known faulty locations, fixed manifests and explicit metric
                  denominators.
                </p>
              </div>
            </article>
            <article>
              <ShieldCheck />
              <div>
                <h3>Verification with boundaries</h3>
                <p>
                  Passing tests support a specified repair. They do not prove
                  full correctness.
                </p>
              </div>
            </article>
            <article>
              <Cpu />
              <div>
                <h3>Your machine. Your models.</h3>
                <p>
                  Ollama, SQLite and restricted Docker execution. Source stays
                  with your local engine.
                </p>
              </div>
            </article>
          </div>
        </div>
      </section>
      <section className="wrap stack">
        <span>BUILT WITH OPEN TOOLS</span>
        <strong>Next.js</strong>
        <strong>FastAPI</strong>
        <strong>LangGraph</strong>
        <strong>Ollama</strong>
        <strong>Docker</strong>
        <strong>SQLite</strong>
      </section>
      <section className="wrap bottom-cta">
        <div>
          <h2>Start with a bug you can inspect.</h2>
          <p>No backend needed to explore the prepared example.</p>
        </div>
        <Link className="button primary" href="/demo">
          Open interactive demo <ArrowRight size={17} />
        </Link>
      </section>
    </>
  );
}
