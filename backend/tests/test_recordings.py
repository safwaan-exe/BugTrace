"""Check bundled public measurements against their raw records and immutable fixture sources."""

import json
from pathlib import Path
from backend.app.execution import valid_report
from backend.app.patching import validate_edits, validate_evidence
from backend.app.schemas import RecordedProposal


def test_bundled_experiment_has_exact_case_strategy_pairs():
    bundled = json.loads(Path("apps/web/lib/benchmark-fixture.json").read_text(encoding="utf-8"))
    metadata = bundled["metadata"]
    rows = bundled["results"]
    raw = [
        json.loads(line) for line in Path(bundled["source_artifact"]).read_text(encoding="utf-8").splitlines()
    ]
    assert rows == raw
    pairs = {(r["case"], r["strategy"]) for r in rows}
    assert pairs == {(case, strategy) for case in metadata["cases"] for strategy in metadata["strategies"]}
    assert len(rows) == len(pairs) == len({r["id"] for r in rows})
    for row in rows:
        assert row["experiment"] == metadata["experiment"]
        assert row["config"]["model"] == metadata["model"]
        assert row["config"]["context"] == metadata["context"]
        assert row["duration"] > 0
        assert row["events"][-1]["stage"] == "finalize"
        if row.get("patch"):
            proposal = RecordedProposal.model_validate(
                {"hypotheses": row["hypotheses"], "edits": row["edits"]}
            )
            validate_evidence(proposal, row["retrieval"])
            _, diff = validate_edits(Path("benchmarks/fixtures") / row["case"], proposal.edits)
            assert diff == row["patch"]
        if row["category"] == "VERIFIED_FIX":
            assert row["status"] == "verified"
            for stage, exit_code in [("baseline", 1), ("verification", 0), ("regression", 0)]:
                outcome = row[stage]
                assert outcome["exit_code"] == exit_code and outcome["valid"]
                assert valid_report(outcome["report"], exit_code)
            assert row["baseline"]["report"]["nodeids"] == row["verification"]["report"]["nodeids"]
