"""Package a genuine saved built-in repair as the public, explicitly prerecorded demo."""

import argparse
import json
from pathlib import Path
from backend.app.execution import valid_report
from backend.app.patching import validate_edits, validate_evidence
from backend.app.schemas import RecordedProposal


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("result", type=Path, help="Single-run results.jsonl from scripts/evaluate.py")
    args = parser.parse_args()
    rows = [json.loads(line) for line in args.result.read_text(encoding="utf-8").splitlines() if line]
    run = next((r for r in rows if r.get("case") == "boundary" and r.get("category") == "VERIFIED_FIX"), None)
    if not run:
        parser.error("A verified boundary case is required; expected outcomes are not recordings")
    for name, code in [("baseline", 1), ("verification", 0), ("regression", 0)]:
        outcome = run[name]
        if (
            outcome["exit_code"] != code
            or not valid_report(outcome.get("report"), code)
            or not outcome["valid"]
        ):
            parser.error(f"Invalid {name} execution")
    if run["baseline"]["report"]["nodeids"] != run["verification"]["report"]["nodeids"]:
        parser.error("The failing test collection changed")
    fixture_path = Path("apps/web/lib/demo-fixture.json")
    fixture = json.loads(fixture_path.read_text(encoding="utf-8"))
    proposal = RecordedProposal.model_validate({"hypotheses": run["hypotheses"], "edits": run["edits"]})
    prompt_spans = next(
        (
            call["evidence_spans"]
            for call in reversed(run.get("model_calls", []))
            if call.get("stage") == "Proposal" and "evidence_spans" in call
        ),
        run["retrieval"],
    )
    validate_evidence(proposal, prompt_spans)
    _, diff = validate_edits(Path("examples/seeded-python-bugs"), proposal.edits)
    if diff != run["patch"]:
        parser.error("Recorded patch no longer matches the bundled source")
    experiment = json.loads((args.result.parent / "experiment.json").read_text(encoding="utf-8"))
    fixture.update(
        label="Prerecorded local Ollama + Docker repair",
        patch=run["patch"],
        expected_before="Recorded baseline: failing test failed (exit 1).",
        expected_after="Recorded verification: original test passed; full regression suite passed (exit 0).",
        stages=["Bug report", "Retrieved source", "Diagnosis", "Patch review", "Recorded verification"],
        hypothesis=run["hypotheses"][0]["explanation"],
        recording={
            "id": run["id"],
            "created_at": run["created_at"],
            "revision": run["commit"],
            "model": run["config"]["model"],
            "strategy": run["config"]["strategy"],
            "duration": run["duration"],
            "image_id": experiment["runner_image_id"],
            "source_artifact": args.result.as_posix(),
            "config": run["config"],
            "baseline": run["baseline"],
            "verification": run["verification"],
            "regression": run["regression"],
            "events": run["events"],
            "hypotheses": run["hypotheses"],
            "model_calls": run["model_calls"],
        },
    )
    fixture_path.write_text(json.dumps(fixture, indent=2) + "\n", encoding="utf-8")
    print(f"Recorded demo packaged from {run['id']}; no live generation occurs in the public demo.")


if __name__ == "__main__":
    main()
