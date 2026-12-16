"""Measure retrieval on the three pinned held-out cases using verified local caches."""

import argparse
import hashlib
import json
from pathlib import Path
from statistics import mean

from backend.app.retrieval import index, retrieve
from scripts.replay_public_case import cached_source


UPSTREAM = Path("benchmarks/upstream")
SOURCE_FILE = "more_itertools/more.py"
# Buggy-side lines from the pinned upstream fixes. For insertions, use the
# preceding line as an anchor. These labels are never passed to retrieval.
TARGET_LINES = {
    "more-itertools-chunked-even": [4629],
    "more-itertools-ichunked": [3720],
    "more-itertools-numeric-range": [2379, 2380, 2414],
}
REPRODUCER = "tests/test_bugtrace_reproduction.py"


def rank_case(case_id, target_lines):
    directory = UPSTREAM / case_id
    case = json.loads((directory / "case.json").read_text(encoding="utf-8"))
    root = cached_source(case, case["buggy_commit"], "buggy", (directory / "reproduce.py").read_bytes())
    chunks, errors = index(root)
    chunks = [chunk for chunk in chunks if chunk["path"] != REPRODUCER]
    if not any(chunk["path"] == SOURCE_FILE for chunk in chunks):
        raise RuntimeError(f"Target file was not indexed for {case_id}")
    rankings = {}
    for name, lexical_only in [("bm25", True), ("current", False)]:
        ranked = retrieve(chunks, case["issue"], limit=len(chunks), lexical_only=lexical_only)
        files = list(dict.fromkeys(chunk["path"] for chunk in ranked))
        line_ranks = [
            next(
                (
                    rank
                    for rank, chunk in enumerate(ranked, 1)
                    if chunk["path"] == SOURCE_FILE and chunk["start"] <= line <= chunk["end"]
                ),
                None,
            )
            for line in target_lines
        ]
        rankings[name] = {
            "file_rank": files.index(SOURCE_FILE) + 1,
            "line_chunk_ranks": line_ranks,
            "top_chunks": [
                {key: chunk[key] for key in ("path", "symbol", "start", "end", "score", "method")}
                for chunk in ranked[:10]
            ],
        }
    return {
        "case": case_id,
        "commit": case["buggy_commit"],
        "issue": case["issue"],
        "target_file": SOURCE_FILE,
        "target_lines": target_lines,
        "indexed_chunks": len(chunks),
        "parse_errors": errors,
        "rankings": rankings,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    rows = [rank_case(case, lines) for case, lines in TARGET_LINES.items()]
    summary = {}
    for name in ("bm25", "current"):
        rankings = [row["rankings"][name] for row in rows]
        file_ranks = [ranking["file_rank"] for ranking in rankings]
        summary[name] = {
            "file_hit_count_at_k": {k: sum(rank <= k for rank in file_ranks) for k in (1, 5, 10)},
            "file_mrr": mean(1 / rank for rank in file_ranks),
            "all_target_lines_hit_count_at_k": {
                k: sum(
                    all(rank is not None and rank <= k for rank in ranking["line_chunk_ranks"])
                    for ranking in rankings
                )
                for k in (1, 5, 10)
            },
        }
    report = {
        "case_count": len(rows),
        "retrieval_sha256": hashlib.sha256(Path("backend/app/retrieval.py").read_bytes()).hexdigest(),
        "summary": summary,
        "cases": rows,
    }
    args.output.parent.mkdir(parents=True, exist_ok=True)
    with args.output.open("x", encoding="utf-8") as output:
        print(json.dumps(report, indent=2), file=output)
    print(json.dumps(summary, indent=2))


if __name__ == "__main__":
    main()
