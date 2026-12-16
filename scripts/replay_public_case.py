"""Replay a pinned public case from verified BugTrace caches without GitHub requests.

The engine keeps its prepared-input content fingerprint; upstream provenance is
recorded separately. Cached tracked files and the added reproducer are verified
before any test execution, which remains Docker-only.
"""

import argparse
import hashlib
import json
import uuid
import platform
from pathlib import Path
import httpx
from backend.app.config import settings
from backend.app.execution import run_tests
from backend.app.persistence import Store, now
from backend.app.repository import EngineError, git
from backend.app.schemas import RunRequest
from backend.app.workflow import Engine

CACHE_ROOT = Path(".bugtrace/public-cases")
CASES = ["more-itertools-chunked-even", "more-itertools-ichunked", "more-itertools-numeric-range"]


def cached_source(case, sha, kind, reproducer):
    for root in sorted(CACHE_ROOT.glob(f"*/controls/{kind}")):
        try:
            if root.is_symlink() or not root.resolve().is_relative_to(CACHE_ROOT.resolve()):
                continue
            if git(root, "rev-parse", "HEAD") != sha:
                continue
            if git(root, "remote", "get-url", "origin") != case["url"] + ".git":
                continue
            git(root, "diff", "--no-ext-diff", "--no-textconv", "--exit-code", "HEAD", "--")
            tracked = set(git(root, "ls-files", "-z").split("\0")) - {""}
            actual = {
                p.relative_to(root).as_posix()
                for p in root.rglob("*")
                if p.is_file() and p.relative_to(root).parts[0] != ".git"
            }
            if actual != tracked | {"tests/test_bugtrace_reproduction.py"}:
                continue
            if any(p.is_symlink() for p in root.rglob("*")):
                continue
            if (root / "tests/test_bugtrace_reproduction.py").read_bytes() != reproducer:
                continue
            return root
        except (EngineError, OSError):
            continue
    raise RuntimeError(f"No intact previously validated {kind} cache for {sha}")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--case",
        choices=[
            "more-itertools-all-unique",
            *CASES,
            "more-itertools-split-empty",
            "more-itertools-falsy-exception",
        ],
        required=True,
    )
    parser.add_argument("--model", required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--context", type=int, default=6144)
    parser.add_argument("--max-tokens", type=int, default=2048)
    parser.add_argument("--timeout", type=int, default=300)
    parser.add_argument("--attempts", type=int, default=2)
    parser.add_argument("--ranker", choices=("bm25", "current"), default="current")
    args = parser.parse_args()
    source = Path("benchmarks/upstream") / args.case
    case = json.loads((source / "case.json").read_text(encoding="utf-8"))
    reproducer = (source / "reproduce.py").read_bytes()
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
    roots = {
        label: cached_source(case, case[key], label, reproducer)
        for label, key in [("buggy", "buggy_commit"), ("upstream_fixed", "fixed_commit")]
    }
    args.output.mkdir(parents=True, exist_ok=False)
    settings.data = Path(".bugtrace/public-replays").resolve() / uuid.uuid4().hex
    metadata = dict(
        case=case,
        created_at=now(),
        model=args.model,
        context=args.context,
        max_tokens=args.max_tokens,
        timeout=args.timeout,
        attempts=args.attempts,
        ranker=args.ranker,
        runtime={"python": platform.python_version(), "platform": platform.platform()},
        source_mode="verified cached snapshot replay; no GitHub requests",
        upstream_commit=case["buggy_commit"],
        reproducer_sha256=hashlib.sha256(reproducer).hexdigest(),
        engine_sha256={
            p.name: hashlib.sha256(p.read_bytes()).hexdigest() for p in Path("backend/app").glob("*.py")
        },
        controls={},
    )
    with httpx.Client(base_url="http://127.0.0.1:11434", trust_env=False, timeout=10) as client:
        version = client.get("/api/version")
        version.raise_for_status()
        tags = client.get("/api/tags")
        tags.raise_for_status()
        metadata["ollama_version"] = version.json().get("version")
        metadata["model_digest"] = next(
            (m.get("digest") for m in tags.json().get("models", []) if m.get("name") == args.model), None
        )

    def save():
        (args.output / "result.json").write_text(json.dumps(metadata, indent=2) + "\n", encoding="utf-8")

    for label, root in roots.items():
        print(f"Cached control: {label}", flush=True)
        result = run_tests(root, case["test_command"])
        regression = run_tests(root, case["regression_command"])
        metadata["controls"][label] = dict(
            commit=git(root, "rev-parse", "HEAD"), reproduction=result, regression=regression
        )
        if label == "buggy":
            metadata["runner_image_id"] = result.get("image_id")
        save()
        if not result["valid"] or result["exit_code"] != (1 if label == "buggy" else 0):
            raise RuntimeError(f"{label} reproduction control failed")
        if not regression["valid"] or regression["exit_code"] != 0:
            raise RuntimeError(f"{label} regression control failed")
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
            cached_upstream_commit=case["buggy_commit"],
            reproduction=dict(
                path="tests/test_bugtrace_reproduction.py",
                sha256=metadata["reproducer_sha256"],
                origin="BugTrace supplied reproducer; not upstream tracked content",
            ),
        )
    )
    print(f"Model replay: {args.model}; {case['id']}", flush=True)
    Engine(store).execute(rid, prepared=roots["buggy"], lexical_only=args.ranker == "bm25")
    metadata["model_run"] = store.get(rid)
    metadata["events"] = store.events(rid)
    save()
    print(metadata["model_run"]["category"], flush=True)
    if metadata["model_run"]["category"] != "VERIFIED_FIX":
        raise SystemExit(1)


if __name__ == "__main__":
    main()
