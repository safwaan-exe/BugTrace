"""Run built-in cases sequentially with real Ollama and Docker; persist and export every outcome.

Run from the repository root with the backend stopped so only one job uses local resources.
No ground-truth edit or test result is supplied to the model.
"""

import argparse
import json
import platform
import subprocess
import uuid
import hashlib
import httpx
from pathlib import Path
from backend.app.config import settings
from backend.app.evaluation import metrics
from backend.app.persistence import Store, now
from backend.app.schemas import BUILTIN_CASES, RunRequest
from backend.app.workflow import Engine


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--model", required=True)
    parser.add_argument("--cases", nargs="+", choices=sorted(BUILTIN_CASES), default=sorted(BUILTIN_CASES))
    parser.add_argument(
        "--strategies",
        nargs="+",
        choices=["minimal", "retrieval", "diagnosis", "full"],
        default=["minimal", "retrieval", "diagnosis", "full"],
    )
    parser.add_argument("--context", type=int, default=4096)
    parser.add_argument("--max-tokens", type=int, default=1024)
    parser.add_argument("--timeout", type=int, default=180)
    parser.add_argument("--attempts", type=int, default=2)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    args.output.mkdir(parents=True, exist_ok=False)
    manifest = {
        c["id"]: c for c in map(json.loads, Path("benchmarks/manifest.jsonl").read_text().splitlines())
    }
    experiment = uuid.uuid4().hex
    settings.data = Path(".bugtrace/evaluations") / experiment
    store = Store(settings.data)
    engine = Engine(store)
    rows = []
    metadata = {
        "experiment": experiment,
        "created_at": now(),
        "model": args.model,
        "platform": platform.platform(),
        "python": platform.python_version(),
        "context": args.context,
        "max_tokens": args.max_tokens,
        "timeout": args.timeout,
        "strategies": args.strategies,
        "cases": args.cases,
        "attempts": args.attempts,
        "engine_sha256": {
            path.name: hashlib.sha256(path.read_bytes()).hexdigest()
            for path in Path("backend/app").glob("*.py")
        },
        "runner_image_id": subprocess.run(
            ["docker", "image", "inspect", "--format", "{{.Id}}", "bugtrace-runner:local"],
            capture_output=True,
            text=True,
            check=True,
        ).stdout.strip(),
    }
    with httpx.Client(base_url="http://127.0.0.1:11434", trust_env=False, timeout=10) as client:
        version = client.get("/api/version")
        version.raise_for_status()
        tags = client.get("/api/tags")
        tags.raise_for_status()
        metadata["ollama_version"] = version.json().get("version")
        metadata["model_digest"] = next(
            (item.get("digest") for item in tags.json().get("models", []) if item.get("name") == args.model),
            None,
        )
    (args.output / "experiment.json").write_text(json.dumps(metadata, indent=2) + "\n", encoding="utf-8")
    for case_id in args.cases:
        case = manifest[case_id]
        for strategy in args.strategies:
            rid = uuid.uuid4().hex
            request = RunRequest(
                url="builtin://" + case_id,
                issue=case["issue"],
                model=args.model,
                strategy=strategy,
                context=args.context,
                max_tokens=args.max_tokens,
                timeout=args.timeout,
                attempts=args.attempts,
                test_command=case["test_command"],
            )
            run = {
                "id": rid,
                "status": "running",
                "created_at": now(),
                "config": request.model_dump(),
                "approved": False,
                "retrieval": [],
                "hypotheses": [],
                "model_calls": [],
            }
            store.save(run)
            print(f"{case_id}/{strategy}: starting {rid}", flush=True)
            engine.execute(rid)
            result = store.get(rid)
            result.update(
                case=case_id,
                strategy=strategy,
                experiment=experiment,
                ground_truth=case["ground_truth"],
                events=store.events(rid),
            )
            store.benchmark(result)
            rows.append(result)
            with (args.output / "results.jsonl").open("a", encoding="utf-8") as output:
                output.write(json.dumps(result) + "\n")
            summary = {
                "overall": metrics(rows),
                "by_strategy": {s: metrics([r for r in rows if r["strategy"] == s]) for s in args.strategies},
            }
            (args.output / "summary.json").write_text(json.dumps(summary, indent=2) + "\n", encoding="utf-8")
            print(
                f"{case_id}/{strategy}: {result.get('category')} ({result['duration']:.1f}s) — {result.get('message')}",
                flush=True,
            )
    print(json.dumps(summary, indent=2), flush=True)


if __name__ == "__main__":
    main()
