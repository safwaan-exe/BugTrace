"""Compare the two rankers on frozen SWE-bench Lite localization cases."""

import argparse
import hashlib
import json
import re
from pathlib import Path
from statistics import mean
from tempfile import TemporaryDirectory
from time import perf_counter

import httpx

from backend.app.repository import git
from backend.app.retrieval import index, retrieve


MANIFEST = Path("benchmarks/swe-lite-localization.json")


def evaluate(row, case, hybrid=None, candidates_per_ranker=None):
    instance = case["instance"]
    commit = case["base_commit"]
    repo, _ = instance.rsplit("-", 1)
    repo = repo.replace("__", "/")
    if row["repo"] != repo or row["base_commit"] != commit:
        raise ValueError(f"Dataset metadata changed for {instance}")
    paths = re.findall(r"(?m)^diff --git a/(\S+) b/\S+$", row["patch"])
    target = case["target_file"]
    if paths != [target]:
        raise ValueError(f"Dataset target changed for {instance}")
    for field, checksum in [("problem_statement", "issue_sha256"), ("patch", "patch_sha256")]:
        if hashlib.sha256(row[field].encode()).hexdigest() != case[checksum]:
            raise ValueError(f"Dataset field {field} changed for {instance}")
    with TemporaryDirectory(prefix="bugtrace-swe-") as tmp:
        root = Path(tmp)
        git(root, "init", "--quiet")
        git(root, "fetch", "--depth=1", "--no-tags", f"https://github.com/{repo}.git", commit, timeout=120)
        git(root, "-c", "core.symlinks=false", "checkout", "--detach", "FETCH_HEAD")
        if git(root, "rev-parse", "HEAD") != commit:
            raise RuntimeError(f"Unexpected checkout for {instance}")
        started = perf_counter()
        chunks, errors = index(root)
        parse_seconds = perf_counter() - started
    ranks = {}
    timing = {}
    query = row["problem_statement"]
    for name, lexical_only in (("bm25", True), ("current", False)):
        started = perf_counter()
        ranked = retrieve(chunks, query, limit=len(chunks), lexical_only=lexical_only)
        timing[name] = {"query_seconds": perf_counter() - started}
        if lexical_only:
            lexical = ranked
        files = list(dict.fromkeys(chunk["path"] for chunk in ranked))
        ranks[name] = files.index(target) + 1 if target in files else None
    if hybrid:
        started = perf_counter()
        if candidates_per_ranker:
            candidates = {
                (chunk["path"], chunk["start"], chunk["end"], chunk["symbol"]): chunk
                for ranking in (lexical, ranked)
                for chunk in ranking[:candidates_per_ranker]
            }
            shortlist = [
                chunk
                for chunk in lexical
                if (chunk["path"], chunk["start"], chunk["end"], chunk["symbol"]) in candidates
            ]
        else:
            shortlist = lexical
        fused, timing["hybrid"] = hybrid.rank(shortlist, query, commit, lexical=shortlist)
        timing["hybrid"]["query_seconds"] = (
            perf_counter() - started - timing["hybrid"]["index_seconds"] + timing["bm25"]["query_seconds"]
        )
        if candidates_per_ranker:
            timing["hybrid"]["query_seconds"] += timing["current"]["query_seconds"]
        timing["hybrid"]["candidate_chunks"] = len(shortlist)
        # Report misses outside the candidate pool honestly rather than ranking the tail.
        files = list(dict.fromkeys(chunk["path"] for chunk in fused))
        ranks["hybrid"] = files.index(target) + 1 if target in files else None
    return {
        **case,
        "indexed_chunks": len(chunks),
        "parse_errors": errors,
        "file_ranks": ranks,
        "parse_seconds": parse_seconds,
        "timing": timing,
    }


def summarize(results):
    summary = {}
    for name in results[0]["file_ranks"]:
        ranks = [row["file_ranks"][name] for row in results]
        summary[name] = {
            "file_hit_count_at_k": {
                k: sum(rank is not None and rank <= k for rank in ranks) for k in (1, 5, 10)
            },
            "file_mrr": mean(1 / rank if rank else 0 for rank in ranks),
            "mean_query_seconds": mean(row["timing"][name]["query_seconds"] for row in results),
        }
    return summary


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--partition", choices=("development", "held_out", "all"), default="development")
    parser.add_argument("--embedding-model", help="Enable BM25 + FAISS using this local Ollama model")
    parser.add_argument(
        "--candidates-per-ranker", type=int, help="Embed the union of each baseline's top N chunks"
    )
    args = parser.parse_args()
    if args.candidates_per_ranker is not None and (
        args.candidates_per_ranker < 1 or not args.embedding_model
    ):
        parser.error("--candidates-per-ranker requires a positive count and --embedding-model")
    if args.output.exists():
        parser.error("Choose a new path for --output")
    hybrid = None
    if args.embedding_model:
        from backend.app.hybrid import HybridRetriever

        hybrid = HybridRetriever(args.embedding_model, Path(".bugtrace/embedding-cache"))
    manifest = json.loads(MANIFEST.read_text(encoding="utf-8"))
    response = httpx.get(
        "https://datasets-server.huggingface.co/rows",
        params={
            "dataset": manifest["dataset"],
            "config": "default",
            "split": manifest["split"],
            "offset": 0,
            "length": 23,
        },
        timeout=30,
    )
    response.raise_for_status()
    rows = {item["row"]["instance_id"]: item["row"] for item in response.json()["rows"]}
    cases = [case for case in manifest["cases"] if args.partition in ("all", case["partition"])]
    results = []
    for case in cases:
        print(f"Indexing {case['instance']} ({case['partition']})", flush=True)
        results.append(evaluate(rows[case["instance"]], case, hybrid, args.candidates_per_ranker))
    summary = {
        partition: summarize([row for row in results if row["partition"] == partition])
        for partition in dict.fromkeys(row["partition"] for row in results)
    }
    report = {
        "dataset": manifest["dataset"],
        "split": manifest["split"],
        "manifest_sha256": hashlib.sha256(MANIFEST.read_bytes()).hexdigest(),
        "case_count": len(results),
        "retrieval_sha256": hashlib.sha256(Path("backend/app/retrieval.py").read_bytes()).hexdigest(),
        "summary": summary,
        "cases": results,
    }
    if hybrid:
        report["embedding_model"] = {"name": hybrid.model, "digest": hybrid.digest}
        report["hybrid_sha256"] = hashlib.sha256(Path("backend/app/hybrid.py").read_bytes()).hexdigest()
        report["candidates_per_ranker"] = args.candidates_per_ranker
    args.output.parent.mkdir(parents=True, exist_ok=True)
    with args.output.open("x", encoding="utf-8") as output:
        print(json.dumps(report, indent=2), file=output)
    print(json.dumps(summary, indent=2))


if __name__ == "__main__":
    main()
