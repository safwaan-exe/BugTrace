"""Reproduce a real pinned upstream bug, check its upstream fix, then test a local model.

All upstream Python execution occurs in the restricted Docker runner. Only the
buggy checkout and issue description reach the model; the upstream fix is a control.
"""

import argparse
import hashlib
import json
import platform
import subprocess
import uuid
from pathlib import Path
import httpx

from backend.app.config import settings
from backend.app.execution import run_tests
from backend.app.persistence import Store, now
from backend.app.repository import checkout
from backend.app.schemas import RepositoryRequest, RunRequest
from backend.app.workflow import Engine


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--model", default="qwen2.5-coder:3b")
    parser.add_argument(
        "--case",
        default="more-itertools-all-unique",
        choices=[
            "more-itertools-all-unique",
            "more-itertools-chunked-even",
            "more-itertools-ichunked",
            "more-itertools-numeric-range",
            "more-itertools-split-empty",
            "more-itertools-falsy-exception",
        ],
    )
    parser.add_argument("--output", type=Path, required=True, help="New output directory, never overwritten")
    parser.add_argument("--controls-only", action="store_true")
    parser.add_argument("--context", type=int, default=4096)
    parser.add_argument("--max-tokens", type=int, default=1024)
    parser.add_argument("--timeout", type=int, default=180)
    parser.add_argument("--attempts", type=int, choices=(1, 2, 3), default=2)
    args = parser.parse_args()
    source = Path(__file__).resolve().parents[1] / "benchmarks/upstream" / args.case
    case = json.loads((source / "case.json").read_text(encoding="utf-8"))
    args.output.mkdir(parents=True, exist_ok=False)
    # Isolated state avoids touching a running API's jobs or database.
    settings.data = Path(".bugtrace/public-cases").resolve() / uuid.uuid4().hex
    metadata = dict(
        case=case,
        created_at=now(),
        model=args.model,
        context=args.context,
        max_tokens=args.max_tokens,
        timeout=args.timeout,
        attempts=args.attempts,
        reproducer_sha256=hashlib.sha256((source / "reproduce.py").read_bytes()).hexdigest(),
        runner_image_id=subprocess.run(
            ["docker", "image", "inspect", "--format", "{{.Id}}", "bugtrace-runner:local"],
            capture_output=True,
            text=True,
            check=True,
        ).stdout.strip(),
        controls={},
    )
    metadata["runtime"] = {"python": platform.python_version(), "platform": platform.platform()}
    metadata["engine_sha256"] = {
        path.name: hashlib.sha256(path.read_bytes()).hexdigest()
        for path in (Path(__file__).resolve().parents[1] / "backend/app").glob("*.py")
    }
    if not args.controls_only:
        with httpx.Client(base_url="http://127.0.0.1:11434", trust_env=False, timeout=10) as client:
            version = client.get("/api/version")
            version.raise_for_status()
            tags = client.get("/api/tags")
            tags.raise_for_status()
            metadata["ollama_version"] = version.json().get("version")
            metadata["model_digest"] = next(
                (
                    item.get("digest")
                    for item in tags.json().get("models", [])
                    if item.get("name") == args.model
                ),
                None,
            )

    def save():
        (args.output / "result.json").write_text(json.dumps(metadata, indent=2) + "\n", encoding="utf-8")

    save()
    for label, sha in [("buggy", case["buggy_commit"]), ("upstream_fixed", case["fixed_commit"])]:
        print(f"Control: {label} {sha}", flush=True)
        root = settings.data / "controls" / label
        actual = checkout(RepositoryRequest(url=case["url"], ref=sha), root)
        if actual != sha:
            raise RuntimeError("Checkout did not match the pinned commit")
        destination = root / "tests/test_bugtrace_reproduction.py"
        if destination.exists():
            raise RuntimeError("Reproducer would overwrite upstream content")
        destination.write_bytes((source / "reproduce.py").read_bytes())
        result = run_tests(root, case["test_command"])
        regression = run_tests(root, case["regression_command"])
        metadata["controls"][label] = dict(commit=actual, reproduction=result, regression=regression)
        save()
        expected = 1 if label == "buggy" else 0
        if not result["valid"] or result["exit_code"] != expected:
            raise RuntimeError(f"{label} reproduction control failed; inspect result.json")
        if not regression["valid"] or regression["exit_code"] != 0:
            raise RuntimeError(f"{label} regression control failed; inspect result.json")
        print(f"  reproduction exit={expected}; regression passed", flush=True)
    if args.controls_only:
        print("PASS: genuine failure reproduced; upstream fixed revision passes. Model not tested.")
        return
    request = RunRequest(
        url=case["url"],
        ref=case["buggy_commit"],
        issue=case["issue"],
        test_command=case["test_command"],
        regression_command=case["regression_command"],
        model=args.model,
        context=args.context,
        max_tokens=args.max_tokens,
        timeout=args.timeout,
        attempts=args.attempts,
    )
    store = Store(settings.data)
    rid = uuid.uuid4().hex
    store.save(
        dict(
            id=rid,
            status="running",
            created_at=now(),
            config=request.model_dump(),
            approved=False,
            retrieval=[],
            hypotheses=[],
            model_calls=[],
        )
    )
    print(f"Model repair: {args.model}; run {rid}", flush=True)
    Engine(store).execute(rid, reproducer=source / "reproduce.py")
    metadata["model_run"] = store.get(rid)
    metadata["events"] = store.events(rid)
    save()
    result = metadata["model_run"]
    print(f"{result.get('category')}: {result.get('message')}", flush=True)
    print(f"Evidence: {args.output.resolve() / 'result.json'}", flush=True)
    if result.get("category") != "VERIFIED_FIX":
        raise SystemExit(1)


if __name__ == "__main__":
    main()
