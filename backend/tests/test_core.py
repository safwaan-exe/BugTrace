import json
from pathlib import Path
import pytest
from pydantic import ValidationError
from backend.app.config import Settings
from backend.app.schemas import RepositoryRequest, RunRequest, Edit, Proposal, ScopedEdit
from backend.app.repository import safe_path, EngineError
from backend.app.retrieval import index, retrieve
from backend.app.patching import validate_edits, validate_evidence, test_integrity as integrity
from backend.app.execution import command, run_tests
from backend.app.evaluation import metrics
from backend.app.persistence import Store
from backend.app.workflow import Engine
from backend.app import workflow, model


@pytest.mark.parametrize(
    "url",
    [
        "http://github.com/a/b",
        "https://evil.com/a/b",
        "https://github.com/a/b;echo",
        "https://github.com/a/b/../../c",
        "https://user:pass@github.com/a/b",
    ],
)
def test_bad_urls(url):
    with pytest.raises(ValidationError):
        RepositoryRequest(url=url)


def test_url_ref_settings():
    assert RepositoryRequest(url="https://github.com/a/b.git").url == "https://github.com/a/b"
    for ref in ["--upload-pack=x", "../main", "x;whoami"]:
        with pytest.raises(ValidationError):
            RepositoryRequest(url="https://github.com/a/b", ref=ref)
    with pytest.raises(ValidationError):
        Settings(context=999999)


@pytest.mark.parametrize(
    "path", ["../escape.py", "/etc/passwd", "C:/secret", "a\\b.py", ".git/config", ".env"]
)
def test_path_safety(tmp_path, path):
    with pytest.raises(ValueError):
        safe_path(tmp_path, path)


def test_ast_and_retrieval(tmp_path):
    (tmp_path / "calc.py").write_text("import math\n\ndef total(values):\n    return sum(set(values))\n")
    (tmp_path / "bad.py").write_text("def (")
    chunks, errors = index(tmp_path)
    assert errors == ["bad.py"]
    assert chunks[0]["start"] == 3 and chunks[0]["end"] == 4
    result = retrieve(chunks, "calc.py line 4 total duplicate amounts")
    assert result[0]["symbol"] == "total"
    assert "stack frame" in result[0]["method"]
    assert result[0]["source"].startswith("def total")


def test_exact_identifier_outweighs_substring_and_lexical_overlap(tmp_path):
    (tmp_path / "logic.py").write_text(
        "def unique(values):\n    '''normalize callable key false values duplicate'''\n    return values\n\n"
        "def all_unique(values):\n    return True\n"
    )
    chunks, _ = index(tmp_path)
    results = retrieve(chunks, "all_unique ignores a false callable key; normalize duplicate values")
    assert results[0]["symbol"] == "all_unique"
    assert "exact symbol" not in results[1]["method"]
    assert retrieve(chunks, "logic.py line 3 error")[0]["symbol"] == "unique"


@pytest.mark.parametrize(
    "value",
    [
        "pytest tests",
        "python -m pytest tests; whoami",
        "python -m pytest --override-ini=x tests",
        "python -m pytest tests/../a.py",
        "python -m pytest tests | echo",
    ],
)
def test_commands(value):
    with pytest.raises(ValueError):
        command(value)


def test_valid_command():
    assert (
        command("python -m pytest tests/test_logic.py::test_failure")[-1]
        == "tests/test_logic.py::test_failure"
    )


def test_patch(tmp_path):
    (tmp_path / "logic.py").write_text("def f():\n    return 1\n")
    changes, diff = validate_edits(tmp_path, [Edit(path="logic.py", old="return 1", new="return 2")])
    assert "+    return 2" in diff
    assert changes[0][2].endswith("return 2\n")
    assert (tmp_path / "logic.py").read_text().endswith("return 1\n")
    (tmp_path / "test_logic.py").write_text("assert True")
    with pytest.raises(ValueError):
        validate_edits(tmp_path, [Edit(path="test_logic.py", old="True", new="False")])
    with pytest.raises(ValueError):
        validate_edits(tmp_path, [Edit(path="logic.py", old="absent", new="x")])
    before = integrity(tmp_path)
    (tmp_path / "test_logic.py").write_text("assert False")
    assert before != integrity(tmp_path)


def proposal():
    return Proposal.model_validate(
        {
            "hypotheses": [
                {
                    "title": "Boundary",
                    "explanation": "range excludes stop",
                    "evidence": [{"path": "logic.py", "start": 1, "end": 2}],
                    "missing_evidence": "No extra cases",
                    "alternatives": [],
                    "verification_test": "test_failure",
                }
            ],
            "edits": [
                {
                    "path": "logic.py",
                    "start": 1,
                    "end": 2,
                    "old": "return list(range(start, end))",
                    "new": "return list(range(start, end + 1))",
                }
            ],
        }
    )


def test_evidence():
    validate_evidence(proposal(), [{"path": "logic.py", "start": 1, "end": 2}])
    with pytest.raises(ValueError):
        validate_evidence(proposal(), [{"path": "logic.py", "start": 2, "end": 2}])


def test_scoped_edit_changes_only_the_cited_function(tmp_path):
    source = "def first():\n    return 1\n\ndef second():\n    return 1\n"
    (tmp_path / "logic.py").write_text(source)
    edit = ScopedEdit(path="logic.py", start=4, end=5, old="return 1", new="return 2")
    changes, _ = validate_edits(tmp_path, [edit])
    assert changes[0][2] == "def first():\n    return 1\n\ndef second():\n    return 2\n"
    with pytest.raises(ValueError, match="exactly once"):
        validate_edits(tmp_path, [edit.model_copy(update={"start": 1})])
    with pytest.raises(ValueError, match="exactly once"):
        validate_edits(tmp_path, [edit.model_copy(update={"old": "def first()"})])
    with pytest.raises(ValueError, match="exactly once"):
        validate_edits(tmp_path, [edit.model_copy(update={"end": 4, "old": "def second():\n    return 1"})])


def test_edit_must_stay_within_one_span_in_the_model_prompt():
    result = proposal()
    evidence = [{"path": "logic.py", "start": 1, "end": 2}]
    result.edits[0].end = 1
    validate_evidence(result, evidence)
    result.edits[0].end = 3
    with pytest.raises(ValueError, match="within one supplied source span"):
        validate_evidence(result, evidence)


def test_metrics():
    result = metrics(
        [
            {
                "category": "VERIFIED_FIX",
                "status": "verified",
                "duration": 2,
                "ground_truth": {"path": "a.py", "line": 2},
                "retrieval": [{"path": "a.py", "start": 1, "end": 3}],
                "verification": {"valid": True},
            },
            {
                "category": "INCONCLUSIVE",
                "status": "inconclusive",
                "duration": 4,
                "ground_truth": {"path": "a.py", "line": 2},
                "retrieval": [],
            },
        ]
    )
    assert result["verified_fix_rate"] == 0.5
    assert result["mrr"] == 0.5 and result["recall_at_5"] == 0.5
    assert result["median_seconds"] == 3
    assert result["cost_per_verified_fix"] is None
    assert metrics([])["verified_fix_rate"] is None


def test_missing_historical_provider_usage_is_not_reported_as_zero():
    summary = metrics(
        [{"category": "MODEL_OUTPUT_INVALID", "status": "failed", "duration": 1, "model_calls": []}]
    )
    assert summary["model_calls"] is None and summary["tokens"] is None
    assert summary["known_model_calls"] == 0 and summary["usage_complete"] is False
    complete = metrics(
        [
            {
                "category": "MODEL_OUTPUT_INVALID",
                "status": "failed",
                "duration": 1,
                "model_usage_recorded": True,
                "model_calls": [{"input_tokens": 7, "output_tokens": 2}],
            }
        ]
    )
    assert complete["model_calls"] == 1 and complete["tokens"] == 9


def test_store_restart(tmp_path):
    store = Store(tmp_path)
    store.save({"id": "abc", "status": "running"})
    store.event("abc", "index", "complete", duration=1)
    assert store.events("abc")[0]["duration"] == 1
    assert Store(tmp_path).get("abc")["status"] == "inconclusive"


def test_docker_unavailable(monkeypatch, tmp_path):
    monkeypatch.setattr("backend.app.execution.available", lambda: False)
    with pytest.raises(EngineError, match="host execution is disabled"):
        run_tests(tmp_path, "python -m pytest tests")


def test_model_unavailable(monkeypatch):
    monkeypatch.setattr(model, "models", lambda: {"available": False})
    request = RunRequest(url="https://github.com/a/b", issue="boundary failure", model="small")
    with pytest.raises(EngineError, match="Ollama unavailable"):
        model.generate(request, [])


@pytest.mark.parametrize(
    "repair,expected",
    [
        (True, "VERIFIED_FIX"),
        (False, "RETRY_BUDGET_EXHAUSTED"),
        ("regression_then_failure", "RETRY_BUDGET_EXHAUSTED"),
    ],
)
def test_graph_with_mocked_model_and_container(tmp_path, monkeypatch, repair, expected):
    monkeypatch.setattr(workflow.settings, "data", tmp_path)
    store = Store(tmp_path)
    request = RunRequest(
        url="https://github.com/a/b",
        issue="inclusive_range endpoint missing",
        model="mock",
        regression_command="python -m pytest tests/test_logic.py",
    )
    store.save({"id": "run", "status": "running", "config": request.model_dump()})
    monkeypatch.setattr(
        workflow.model, "generate", lambda *args: (proposal(), {"input_tokens": 10, "output_tokens": 20})
    )
    calls = []
    prompts = []

    def generate(*args):
        prompts.append(args)
        candidate = proposal()
        if repair == "regression_then_failure" and len(prompts) == 2:
            candidate.edits[0].new = "return []"
        return candidate, {"input_tokens": 10, "output_tokens": 20}

    monkeypatch.setattr(workflow.model, "generate", generate)

    def fake_tests(root, cmd, cancel):
        calls.append(cmd)
        fail = root.name == "original" or not repair
        if repair == "regression_then_failure":
            fail = root.name != "candidate-0" or cmd == request.regression_command
        return {
            "valid": True,
            "exit_code": 1 if fail else 0,
            "log": (
                "E       assert 1 == 2\nFAILED tests/test_logic.py::test_failure - assert 1 == 2"
                if fail
                else "1 passed"
            ),
            "duration": 0.1,
            "report": {
                "collected": 1,
                "passed": 0 if fail else 1,
                "failed": 1 if fail else 0,
                "nodeids": ["tests/test_logic.py::test_failure"],
            },
        }

    monkeypatch.setattr(workflow.execution, "run_tests", fake_tests)
    Engine(store).execute("run", Path("benchmarks/fixtures/boundary"))
    run = store.get("run")
    assert run["category"] == expected
    assert len(run["attempts"]) == (1 if repair is True else 2)
    assert "assert 1 == 2" in prompts[0][3]["log"]
    if not repair:
        feedback = json.loads(prompts[1][2])
        assert feedback["previous_diff"].startswith("--- a/logic.py")
        assert feedback["previous_edits"][0]["path"] == "logic.py"
        assert feedback["failure"]["failed_tests"] == [
            {"test": "tests/test_logic.py::test_failure", "message": "assert 1 == 2"}
        ]
        assert feedback["failure"]["assertions"] == ["assert 1 == 2"]
        assert run["attempts"][1] == {"number": 2, "outcome": "duplicate_patch", "duplicate_of": 1}
        assert (
            sum(
                event["stage"] == "verify_original_failure" and event["status"] == "complete"
                for event in store.events("run")
            )
            == 1
        )
    if repair == "regression_then_failure":
        assert run["attempts"][0]["regression"]["exit_code"] == 1
        assert run["attempts"][1]["verification"]["exit_code"] == 1
        assert "regression" not in run
    if repair is True:
        assert calls[-1] == request.regression_command
    assert store.events("run")[-1]["stage"] == "finalize"


def test_cancellation(tmp_path, monkeypatch):
    monkeypatch.setattr(workflow.settings, "data", tmp_path)
    store = Store(tmp_path)
    request = RunRequest(url="https://github.com/a/b", issue="inclusive boundary missing", model="mock")
    store.save({"id": "cancelled", "status": "running", "config": request.model_dump()})
    engine = Engine(store)
    engine.cancelled.add("cancelled")
    engine.execute("cancelled", Path("benchmarks/fixtures/boundary"))
    assert store.get("cancelled")["status"] == "cancelled"


@pytest.mark.parametrize("collection", ["same", "reordered", "removed", "added", "invalid_baseline"])
def test_regression_collection_must_match_baseline(tmp_path, monkeypatch, collection):
    monkeypatch.setattr(workflow.settings, "data", tmp_path)
    store = Store(tmp_path)
    request = RunRequest(
        url="https://github.com/a/b",
        issue="inclusive_range endpoint missing",
        model="mock",
        test_command="python -m pytest tests/test_logic.py::test_failure",
        regression_command="python -m pytest tests",
    )
    store.save({"id": "run", "status": "running", "config": request.model_dump()})
    monkeypatch.setattr(workflow.model, "generate", lambda *args: (proposal(), {}))

    def fake_tests(root, cmd, cancel):
        original = root.name == "original"
        nodes = ["tests/test_logic.py::test_failure"]
        if cmd == request.regression_command:
            nodes += ["tests/test_logic.py::test_existing"]
            if not original:
                if collection == "removed":
                    nodes.pop()
                elif collection == "added":
                    nodes.append("tests/test_logic.py::test_extra")
                elif collection == "reordered":
                    nodes.reverse()
        return {
            "valid": not (
                original and cmd == request.regression_command and collection == "invalid_baseline"
            ),
            "exit_code": 1 if original else 0,
            "log": "failure",
            "duration": 0.1,
            "report": {"nodeids": nodes, "failed": int(original)},
        }

    monkeypatch.setattr(workflow.execution, "run_tests", fake_tests)
    Engine(store).execute("run", Path("benchmarks/fixtures/boundary"))
    run = store.get("run")
    expected = "VERIFIED_FIX" if collection in {"same", "reordered"} else "TEST_EXECUTION_FAILURE"
    assert run["category"] == expected
    assert run["regression_baseline"]["report"]["nodeids"] == [
        "tests/test_logic.py::test_failure",
        "tests/test_logic.py::test_existing",
    ]
    if collection == "invalid_baseline":
        assert not run.get("model_calls")


def test_demo_consistency():
    fixture = json.loads(Path("apps/web/lib/demo-fixture.json").read_text())
    root = Path("examples/seeded-python-bugs")
    assert fixture["source"] == (root / "logic.py").read_text()
    assert fixture["test"] == (root / "tests/test_logic.py").read_text()
    assert fixture["evidence"]["end"] <= len(fixture["source"].splitlines())
    changes, diff = validate_edits(root, proposal().edits)
    assert diff == fixture["patch"]
    recording = fixture["recording"]
    from backend.app.execution import valid_report

    assert recording["baseline"]["exit_code"] == 1
    assert recording["verification"]["exit_code"] == recording["regression"]["exit_code"] == 0
    for outcome in ["baseline", "verification", "regression"]:
        assert valid_report(recording[outcome]["report"], recording[outcome]["exit_code"])
    assert recording["baseline"]["report"]["nodeids"] == recording["verification"]["report"]["nodeids"]
    artifact = [json.loads(line) for line in Path(recording["source_artifact"]).read_text().splitlines()]
    saved = next(row for row in artifact if row["id"] == recording["id"])
    assert saved["patch"] == fixture["patch"] and saved["category"] == "VERIFIED_FIX"


def test_manifest_sources():
    rows = [json.loads(line) for line in Path("benchmarks/manifest.jsonl").read_text().splitlines()]
    assert len(rows) == 7
    for row in rows:
        root = Path("benchmarks/fixtures") / row["id"]
        chunks, errors = index(root)
        assert not errors
        assert retrieve(chunks, row["issue"])
        validate_edits(root, [Edit(**row["expected_edit"])])
        assert row["ground_truth"]["line"] <= len(
            (root / row["ground_truth"]["path"]).read_text().splitlines()
        )


@pytest.mark.parametrize(
    "exit_code,passed,failed,skipped,valid",
    [
        (0, 1, 0, 0, True),
        (1, 0, 1, 0, True),
        (0, 0, 1, 0, False),
        (1, 1, 0, 0, False),
        (0, 0, 0, 1, False),
        (2, 0, 1, 0, False),
    ],
)
def test_report_exit_consistency(exit_code, passed, failed, skipped, valid):
    from backend.app.execution import valid_report

    assert (
        valid_report(
            {
                "collected": 1,
                "passed": passed,
                "failed": failed,
                "skipped": skipped,
                "errors": 0,
                "nodeids": ["tests/test_a.py::test_a"],
            },
            exit_code,
        )
        is valid
    )
