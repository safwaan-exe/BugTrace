import shutil
import time
import json
import hashlib
from pathlib import Path
from typing import TypedDict
from langgraph.graph import StateGraph, START, END
from . import execution, model
from .config import settings
from .patching import validate_edits, validate_evidence, test_integrity
from .repository import checkout, EngineError
from .retrieval import index, retrieve
from .schemas import RunRequest


class State(TypedDict):
    run: dict


def failure_context(outcome):
    # Keep pytest assertions/traceback; omit the potentially large machine report.
    log = "\n".join(line for line in outcome["log"].splitlines() if not line.startswith("BUGTRACE_REPORT="))
    return {
        "command": outcome.get("command", ""),
        "nodeids": [node[:160] for node in outcome["report"]["nodeids"][:3]],
        "log": log[-1100:],
    }


def retry_feedback(proposal, error, outcome=None, diff="", repeated=False):
    # Every candidate starts from the original checkout, never the previous candidate.
    failure = None
    if outcome is not None:
        lines = outcome["log"].splitlines()
        failures = []
        for line in lines:
            name, _, detail = line.removeprefix("FAILED ").partition(" - ")
            if line.startswith("FAILED ") and name in outcome["report"]["nodeids"]:
                failures.append({"test": name[:180], "message": detail[:240]})
        failure = {
            "failed_tests": failures[:3],
            "assertions": [line.strip()[1:].strip()[:200] for line in lines if line.startswith("E ")][:4],
            "log": failure_context(outcome)["log"][-300:] if not failures else "",
        }
    return json.dumps(
        {
            "error": str(error)[:200],
            "previous_edits": [
                {"path": e.path, "start": e.start, "end": e.end, "old": e.old[:180], "new": e.new[:180]}
                for e in proposal.edits[:2]
            ],
            "previous_diff": diff[:400],
            "failure": failure,
            "instruction": (
                (
                    "This patch already failed. Do not submit the same source changes again. "
                    if repeated
                    else ""
                )
                + "Address the failing assertion with a different minimal edit against the original source."
            ),
        }
    )


class Engine:
    def __init__(self, store):
        self.store = store
        self.cancelled = set()

    def event(self, run, stage, action):
        if run["id"] in self.cancelled:
            raise EngineError("INCONCLUSIVE", "Run cancelled")
        self.store.event(run["id"], stage, "running")
        start = time.monotonic()
        try:
            result = action()
        except Exception:
            self.store.event(run["id"], stage, "failed", duration=time.monotonic() - start)
            raise
        self.store.event(run["id"], stage, "complete", duration=time.monotonic() - start)
        self.store.save(run)
        return result

    def execute(
        self, rid, prepared: Path | None = None, reproducer: Path | None = None, *, lexical_only=False
    ):
        run = self.store.get(rid)
        request = RunRequest.model_validate(run["config"])
        if prepared is None and request.url.startswith("builtin://"):
            prepared = (
                Path(__file__).resolve().parents[2]
                / "benchmarks"
                / "fixtures"
                / request.url.removeprefix("builtin://")
            )
        root = settings.data / "workspaces" / rid
        baseline = root / "original"
        started = time.monotonic()

        def prepare(state):
            root.mkdir(parents=True, exist_ok=True)

            def action():
                if prepared:
                    shutil.copytree(prepared, baseline)
                    run["commit"] = (
                        "synthetic:"
                        + __import__("hashlib")
                        .sha256(
                            b"".join(
                                p.relative_to(prepared).as_posix().encode() + b"\0" + p.read_bytes()
                                for p in sorted(prepared.rglob("*.py"))
                            )
                        )
                        .hexdigest()
                    )
                else:
                    run["commit"] = checkout(request, baseline)
                if reproducer is not None:
                    # Internal CLI fixture only; never accept a host path from an API request.
                    destination = baseline / "tests" / "test_bugtrace_reproduction.py"
                    if destination.exists() or not destination.parent.is_dir():
                        raise EngineError("REPOSITORY_UNSUPPORTED", "Unsafe reproduction destination")
                    destination.write_bytes(reproducer.read_bytes())
                    run["reproduction"] = {
                        "path": "tests/test_bugtrace_reproduction.py",
                        "sha256": __import__("hashlib").sha256(reproducer.read_bytes()).hexdigest(),
                        "origin": "BugTrace supplied reproducer; not part of upstream commit",
                    }

            self.event(run, "prepare_repository", action)
            return {"run": run}

        def reproduce(state):
            run["baseline"] = self.event(
                run,
                "reproduce_failure",
                lambda: execution.run_tests(baseline, request.test_command, lambda: rid in self.cancelled),
            )
            outcome = run["baseline"]
            if not outcome["valid"]:
                raise EngineError("TEST_EXECUTION_FAILURE", "Baseline test environment or report was invalid")
            if outcome["exit_code"] != 1 or not outcome["report"]["failed"]:
                raise EngineError("TEST_REPRODUCTION_FAILURE", "A valid failing baseline was not established")
            run["model_failure_context"] = failure_context(outcome)
            regression_baseline = (
                outcome
                if request.regression_command == request.test_command
                else self.event(
                    run,
                    "baseline_regression_tests",
                    lambda: execution.run_tests(
                        baseline, request.regression_command, lambda: rid in self.cancelled
                    ),
                )
            )
            run["regression_baseline"] = regression_baseline
            if not regression_baseline["valid"]:
                raise EngineError(
                    "TEST_EXECUTION_FAILURE", "Baseline regression environment or report was invalid"
                )
            return {"run": run}

        def analyze(state):
            chunks, errors = self.event(run, "index_python", lambda: index(baseline))
            if not chunks:
                raise EngineError("INDEXING_FAILURE", "No supported Python symbols found")
            run["index_warnings"] = errors
            run["tree"] = sorted({c["path"] for c in chunks})
            run["minimal_context"] = sorted(
                (c for c in chunks if not c["is_test"]), key=lambda c: (c["path"], c["start"])
            )[:1]
            run["retrieval"] = self.event(
                run,
                "retrieve_evidence",
                lambda: retrieve(
                    chunks, request.issue + "\n" + request.stack_trace, lexical_only=lexical_only
                ),
            )
            if not run["retrieval"]:
                raise EngineError("RETRIEVAL_MISS", "No code evidence found")
            return {"run": run}

        def repair(state):
            feedback = ""
            budget = request.attempts if request.strategy == "full" else 1
            run["attempts"] = []
            tested = {}
            for attempt in range(budget):
                run["retry_count"] = attempt
                evidence = run["minimal_context"] if request.strategy == "minimal" else run["retrieval"]
                try:
                    proposal, usage = self.event(
                        run,
                        "diagnose_and_generate_patch",
                        lambda: model.generate(request, evidence, feedback, run["model_failure_context"]),
                    )
                except EngineError as exc:
                    run.setdefault("model_calls", []).extend(exc.model_calls)
                    run["model_usage_recorded"] = True
                    raise
                run.setdefault("model_calls", []).extend(usage.get("calls", [usage]))
                run["model_usage_recorded"] = True
                try:
                    validate_evidence(proposal, usage.get("evidence", evidence))
                    changes, diff = validate_edits(baseline, proposal.edits)
                except (ValueError, SyntaxError) as exc:
                    run["attempts"].append(
                        {
                            "number": attempt + 1,
                            "outcome": "invalid_patch_or_evidence",
                            "error": str(exc),
                            "edits": [edit.model_dump() for edit in proposal.edits],
                        }
                    )
                    if attempt + 1 < budget:
                        feedback = retry_feedback(proposal, exc)
                        continue
                    raise EngineError("PATCH_VALIDATION_ERROR", str(exc)) from exc
                fingerprint = hashlib.sha256(
                    json.dumps(
                        sorted((path.relative_to(baseline).as_posix(), after) for path, _, after in changes)
                    ).encode()
                ).hexdigest()
                if fingerprint in tested:
                    previous, reason, failed = tested[fingerprint]
                    run["attempts"].append(
                        {
                            "number": attempt + 1,
                            "outcome": "duplicate_patch",
                            "duplicate_of": previous,
                        }
                    )
                    feedback = retry_feedback(proposal, reason, failed, diff, repeated=True)
                    continue
                run["hypotheses"] = [h.model_dump() for h in proposal.hypotheses]
                run["patch"] = diff
                run["edits"] = [e.model_dump() for e in proposal.edits]
                # Summary reports describe the displayed patch only.
                run.pop("verification", None)
                run.pop("regression", None)
                attempt_record = {"number": attempt + 1, "patch": diff}
                run["attempts"].append(attempt_record)
                candidate = root / f"candidate-{attempt}"
                shutil.copytree(baseline, candidate, ignore=shutil.ignore_patterns(".git"))
                integrity = test_integrity(candidate)
                for path, before, after in changes:
                    (candidate / path.relative_to(baseline)).write_text(after, encoding="utf-8")
                if test_integrity(candidate) != integrity:
                    raise EngineError("PATCH_VALIDATION_ERROR", "Test integrity changed")
                outcome = self.event(
                    run,
                    "verify_original_failure",
                    lambda: execution.run_tests(
                        candidate, request.test_command, lambda: rid in self.cancelled
                    ),
                )
                run["verification"] = outcome
                attempt_record["verification"] = outcome
                base_nodes = run["baseline"]["report"]["nodeids"]
                if not outcome["valid"] or outcome["report"]["nodeids"] != base_nodes:
                    raise EngineError("TEST_EXECUTION_FAILURE", "Invalid report or changed test collection")
                if outcome["exit_code"] == 0:
                    regression = self.event(
                        run,
                        "regression_tests",
                        lambda: execution.run_tests(
                            candidate, request.regression_command, lambda: rid in self.cancelled
                        ),
                    )
                    run["regression"] = regression
                    attempt_record["regression"] = regression
                    if regression["valid"] and set(regression["report"]["nodeids"]) != set(
                        run["regression_baseline"]["report"]["nodeids"]
                    ):
                        raise EngineError("TEST_EXECUTION_FAILURE", "Regression test collection changed")
                    if regression["valid"] and regression["exit_code"] == 0:
                        attempt_record["outcome"] = "verified"
                        run.update(
                            status="verified",
                            category="VERIFIED_FIX",
                            message="Passed the recorded failing and regression tests; this is not proof of full correctness.",
                        )
                        return {"run": run}
                    if not regression["valid"]:
                        raise EngineError("TEST_EXECUTION_FAILURE", "Regression test environment was invalid")
                    run["attempts"][-1]["outcome"] = "regression_failure"
                    tested[fingerprint] = (attempt + 1, "Regression tests failed", regression)
                    if attempt + 1 < budget:
                        feedback = retry_feedback(proposal, "Regression tests failed", regression, diff)
                        continue
                    raise EngineError("REGRESSION_FAILURE", "Regression tests failed")
                reason = "Original failing test still fails"
                tested[fingerprint] = (attempt + 1, reason, outcome)
                feedback = retry_feedback(proposal, reason, outcome, diff)
                run["attempts"][-1]["outcome"] = "failing_test_remains"
            raise EngineError(
                "RETRY_BUDGET_EXHAUSTED",
                "Candidate did not repair the failing test within the attempt budget",
            )

        graph = StateGraph(State)
        for name, fn in [
            ("prepare", prepare),
            ("reproduce", reproduce),
            ("analyze", analyze),
            ("repair", repair),
        ]:
            graph.add_node(name, fn)
        graph.add_edge(START, "prepare")
        graph.add_edge("prepare", "reproduce")
        graph.add_edge("reproduce", "analyze")
        graph.add_edge("analyze", "repair")
        graph.add_edge("repair", END)
        try:
            graph.compile().invoke({"run": run})
        except EngineError as exc:
            run.update(
                status="cancelled"
                if rid in self.cancelled
                else "inconclusive"
                if exc.category
                in {"INCONCLUSIVE", "TEST_EXECUTION_FAILURE", "MODEL_TIMEOUT", "RESOURCE_LIMIT_EXCEEDED"}
                else "failed",
                category=exc.category,
                message=str(exc),
            )
        except Exception as exc:
            run.update(
                status="failed",
                category="INCONCLUSIVE",
                message=f"Unexpected engine error ({type(exc).__name__}); inspect local setup.",
            )
        finally:
            run["duration"] = time.monotonic() - started
            run["finished_at"] = (
                __import__("datetime").datetime.now(__import__("datetime").timezone.utc).isoformat()
            )
            self.store.save(run)
            self.store.event(
                rid, "finalize", run["status"], category=run.get("category"), duration=run["duration"]
            )
            self.cancelled.discard(rid)
