import statistics


def metrics(results):
    n = len(results)
    known = [r for r in results if r.get("ground_truth")]
    ranks = []
    for row in known:
        target = row["ground_truth"]
        ranks.append(
            next(
                (
                    i + 1
                    for i, c in enumerate(row.get("retrieval", []))
                    if c["path"] == target["path"] and c["start"] <= target["line"] <= c["end"]
                ),
                0,
            )
        )
    verified = sum(r.get("category") == "VERIFIED_FIX" for r in results)
    calls = [call for row in results for call in row.get("model_calls", [])]
    usage_complete = all(
        row.get("model_usage_recorded")
        or row.get("category") not in {"MODEL_OUTPUT_INVALID", "MODEL_TIMEOUT"}
        for row in results
    )
    token_complete = usage_complete and all(
        c.get("input_tokens") is not None and c.get("output_tokens") is not None for c in calls
    )
    known_tokens = sum((c.get("input_tokens") or 0) + (c.get("output_tokens") or 0) for c in calls)
    return {
        "cases": n,
        "localization_cases": len(known),
        "recall_at_5": sum(0 < r <= 5 for r in ranks) / len(ranks) if ranks else None,
        "recall_at_10": sum(0 < r <= 10 for r in ranks) / len(ranks) if ranks else None,
        "mrr": sum(1 / r if r else 0 for r in ranks) / len(ranks) if ranks else None,
        "top1": sum(r == 1 for r in ranks) / len(ranks) if ranks else None,
        "verified_fix_rate": verified / n if n else None,
        "regression_rate": sum(r.get("category") == "REGRESSION_FAILURE" for r in results) / n if n else None,
        "valid_test_execution_rate": sum(bool(r.get("verification", {}).get("valid")) for r in results) / n
        if n
        else None,
        "inconclusive_rate": sum(r.get("status") in {"inconclusive", "cancelled"} for r in results) / n
        if n
        else None,
        "median_seconds": statistics.median(r.get("duration", 0) for r in results) if n else None,
        "cost_per_verified_fix": None,
        "model_calls": len(calls) if usage_complete else None,
        "known_model_calls": len(calls),
        "tokens": known_tokens if token_complete else None,
        "known_tokens": known_tokens,
        "usage_complete": usage_complete and token_complete,
    }
