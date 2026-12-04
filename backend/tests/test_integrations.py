"""Opt-in checks; skips are explicit and must never be counted as passes."""

import os
import json
import shutil
from pathlib import Path
import pytest
from backend.app import execution, model
from backend.app.repository import checkout
from backend.app.schemas import RepositoryRequest, RunRequest, Edit
from backend.app.patching import validate_edits, validate_evidence
from backend.app.retrieval import index, retrieve


@pytest.mark.skipif(
    os.getenv("BUGTRACE_DOCKER_TEST") != "1", reason="Set BUGTRACE_DOCKER_TEST=1 with a built Docker runner"
)
def test_real_docker_verification(tmp_path):
    assert execution.available(), "Docker runner is required"
    source = Path("examples/seeded-python-bugs")
    shutil.copytree(source, tmp_path / "candidate")
    root = tmp_path / "candidate"
    baseline = execution.run_tests(root, "python -m pytest tests/test_logic.py::test_failure")
    assert baseline["valid"] and baseline["exit_code"] == 1, baseline["log"]
    changes, _ = validate_edits(
        root,
        [
            Edit(
                path="logic.py",
                old="return list(range(start, end))",
                new="return list(range(start, end + 1))",
            )
        ],
    )
    for path, _, after in changes:
        path.write_text(after)
    result = execution.run_tests(root, "python -m pytest tests")
    assert result["valid"] and result["exit_code"] == 0, result["log"]


@pytest.mark.skipif(
    os.getenv("BUGTRACE_OLLAMA_TEST") != "1",
    reason="Set BUGTRACE_OLLAMA_TEST=1 and BUGTRACE_MODEL for local generation",
)
def test_real_ollama_proposal():
    request = RunRequest(
        url="https://github.com/bugtrace/synthetic",
        model=os.environ["BUGTRACE_MODEL"],
        issue="inclusive_range must include the end value. inclusive_range(1,3) should return [1,2,3].",
        strategy="retrieval",
        timeout=180,
    )
    root = Path("examples/seeded-python-bugs")
    chunks, _ = index(root)
    evidence = retrieve(chunks, request.issue)
    proposal, usage = model.generate(request, evidence)
    validate_evidence(proposal, evidence)
    validate_edits(root, proposal.edits)
    assert usage["calls"]


@pytest.mark.skipif(
    os.getenv("BUGTRACE_GITHUB_TEST") != "1", reason="Set BUGTRACE_GITHUB_TEST=1 for public network ingestion"
)
def test_real_commit_pin(tmp_path):
    sha = checkout(RepositoryRequest(url="https://github.com/octocat/Hello-World"), tmp_path / "repo")
    assert len(sha) == 40 and all(c in "0123456789abcdef" for c in sha)
    assert (tmp_path / "repo" / "README").is_file()


def test_manifest_is_not_in_model_workspace():
    for line in Path("benchmarks/manifest.jsonl").read_text().splitlines():
        case = json.loads(line)
        assert not (Path("benchmarks/fixtures") / case["id"] / "manifest.jsonl").exists()
