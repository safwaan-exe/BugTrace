"""Run paired BM25/current repair attempts on cached upstream cases."""

import argparse
import json
import subprocess
import sys
from pathlib import Path

from scripts.replay_public_case import CASES


def comparable_settings(data):
    run = data["model_run"]
    images = {data["runner_image_id"]}
    for control in data["controls"].values():
        images.update(control[key].get("image_id") for key in ("reproduction", "regression"))
    for key in ("baseline", "regression_baseline", "verification", "regression"):
        if run.get(key):
            images.add(run[key].get("image_id"))
    if len(images) != 1 or None in images or not data["model_digest"]:
        raise ValueError("Missing model digest or inconsistent Docker runner images")
    return {
        key: data[key]
        for key in (
            "model_digest",
            "ollama_version",
            "runner_image_id",
            "upstream_commit",
            "reproducer_sha256",
            "engine_sha256",
        )
    } | {"request": run["config"]}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--model", default="qwen2.5-coder:3b")
    parser.add_argument("--cases", nargs="+", choices=CASES, default=CASES)
    parser.add_argument("--context", type=int, default=4096)
    parser.add_argument("--max-tokens", type=int, default=1024)
    parser.add_argument("--timeout", type=int, default=180)
    parser.add_argument("--attempts", type=int, choices=(1, 2, 3), default=2)
    args = parser.parse_args()
    args.output.mkdir(parents=True, exist_ok=False)
    rows = []
    for i, case in enumerate(args.cases):
        pair = {}
        for ranker in ("bm25", "current") if i % 2 == 0 else ("current", "bm25"):
            output = args.output / case / ranker
            print(f"{case} / {ranker}", flush=True)
            status = subprocess.run(
                [
                    sys.executable,
                    "-m",
                    "scripts.replay_public_case",
                    "--case",
                    case,
                    "--model",
                    args.model,
                    "--ranker",
                    ranker,
                    "--context",
                    str(args.context),
                    "--max-tokens",
                    str(args.max_tokens),
                    "--timeout",
                    str(args.timeout),
                    "--attempts",
                    str(args.attempts),
                    "--output",
                    str(output),
                ]
            ).returncode
            artifact = output / "result.json"
            data = json.loads(artifact.read_text(encoding="utf-8")) if artifact.exists() else {}
            run = data.get("model_run", {})
            pair[ranker] = {
                "category": run.get("category", "CONTROL_OR_SETUP_FAILURE"),
                "status": run.get("status"),
                "duration": run.get("duration"),
                "patch_attempts": len(run.get("attempts", [])),
                "exit_code": status,
                "artifact": artifact.relative_to(args.output).as_posix() if artifact.exists() else None,
            }
            if run and data.get("ranker") == ranker:
                try:
                    pair[ranker]["settings"] = comparable_settings(data)
                except ValueError as exc:
                    pair[ranker]["comparison_error"] = str(exc)
        comparable = bool(pair["bm25"].get("settings")) and pair["bm25"]["settings"] == pair["current"].get(
            "settings"
        )
        rows.append({"case": case, "comparable": comparable, "rankers": pair})
        comparable_rows = [row for row in rows if row["comparable"]]
        summary = {
            "requested_pairs": len(args.cases),
            "completed_pairs": len(rows),
            "comparable_pairs": len(comparable_rows),
            "verified_fixes": {
                ranker: sum(row["rankers"][ranker]["category"] == "VERIFIED_FIX" for row in comparable_rows)
                for ranker in ("bm25", "current")
            },
            "cases": rows,
        }
        (args.output / "summary.json").write_text(json.dumps(summary, indent=2) + "\n", encoding="utf-8")
        print(
            f"Comparable pairs: {summary['comparable_pairs']}; verified: {summary['verified_fixes']}",
            flush=True,
        )
    if not all(row["comparable"] for row in rows):
        raise SystemExit(1)


if __name__ == "__main__":
    main()
