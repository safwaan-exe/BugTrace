import json
import sys
from pathlib import Path
from types import SimpleNamespace
import pytest
from scripts import evaluate_public


@pytest.mark.parametrize("control_failure", [False, True])
def test_public_evaluation_keeps_failures_and_continues(tmp_path, monkeypatch, control_failure):
    output = tmp_path / "evaluation"
    monkeypatch.setattr(
        sys,
        "argv",
        [
            "evaluate_public.py",
            "--models",
            "mock:local",
            "--cases",
            "more-itertools-chunked-even",
            "more-itertools-ichunked",
            "--output",
            str(output),
        ],
    )
    invocations = []

    def run(command):
        invocations.append(command)
        directory = Path(command[command.index("--output") + 1])
        directory.mkdir(parents=True)
        category = "MODEL_OUTPUT_INVALID" if len(invocations) == 1 else "VERIFIED_FIX"
        data = {} if control_failure and len(invocations) == 1 else {"model_run": {"category": category}}
        (directory / "result.json").write_text(json.dumps(data), encoding="utf-8")
        return SimpleNamespace(returncode=1 if len(invocations) == 1 else 0)

    monkeypatch.setattr(evaluate_public.subprocess, "run", run)
    if control_failure:
        with pytest.raises(SystemExit) as error:
            evaluate_public.main()
        assert error.value.code == 1
    else:
        evaluate_public.main()
    summary = json.loads((output / "summary.json").read_text())
    assert len(invocations) == 2
    assert summary["by_model"]["mock:local"] == {"verified": 1, "completed": 2}
    assert summary["results"][0]["category"] == (
        "CONTROL_OR_SETUP_FAILURE" if control_failure else "MODEL_OUTPUT_INVALID"
    )
