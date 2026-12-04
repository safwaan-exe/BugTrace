"""Evaluate frozen pipeline settings on public historical bugs, retaining every outcome.

Runs sequentially; model failures are measurements, not an abort condition.
Upstream code executes only through the restricted Docker runner.
"""

import argparse
import json
import subprocess
import sys
from pathlib import Path

CASES = ["more-itertools-chunked-even", "more-itertools-ichunked", "more-itertools-numeric-range"]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--models", nargs="+", default=["qwen2.5-coder:3b", "phi3:mini"])
    parser.add_argument("--cases", nargs="+", choices=["more-itertools-all-unique", *CASES], default=CASES)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--context", type=int, default=6144)
    parser.add_argument("--max-tokens", type=int, default=2048)
    parser.add_argument("--timeout", type=int, default=300)
    args = parser.parse_args()
    args.output.mkdir(parents=True, exist_ok=False)
    results = []
    for model_index, model in enumerate(args.models):
        for case in args.cases:
            output = args.output / f"model-{model_index + 1}" / case
            print(f"PUBLIC {model} / {case}", flush=True)
            status = subprocess.run(
                [
                    sys.executable,
                    "scripts/test_public_case.py",
                    "--model",
                    model,
                    "--case",
                    case,
                    "--context",
                    str(args.context),
                    "--max-tokens",
                    str(args.max_tokens),
                    "--timeout",
                    str(args.timeout),
                    "--output",
                    str(output),
                ]
            ).returncode
            artifact = output / "result.json"
            data = json.loads(artifact.read_text(encoding="utf-8")) if artifact.exists() else {}
            run = data.get("model_run", {})
            results.append(
                dict(
                    model=model,
                    case=case,
                    exit_code=status,
                    category=run.get("category", "CONTROL_OR_SETUP_FAILURE"),
                    duration=run.get("duration"),
                    artifact=artifact.relative_to(args.output).as_posix(),
                )
            )
            summary = dict(
                context=args.context,
                max_tokens=args.max_tokens,
                timeout=args.timeout,
                results=results,
                by_model={
                    name: dict(
                        verified=sum(r["category"] == "VERIFIED_FIX" for r in results if r["model"] == name),
                        completed=sum(r["model"] == name for r in results),
                    )
                    for name in args.models
                },
            )
            (args.output / "summary.json").write_text(json.dumps(summary, indent=2) + "\n", encoding="utf-8")
            print(json.dumps(results[-1]), flush=True)
    print(json.dumps(summary["by_model"], indent=2), flush=True)
    if any(r["category"] == "CONTROL_OR_SETUP_FAILURE" for r in results):
        raise SystemExit(1)


if __name__ == "__main__":
    main()
