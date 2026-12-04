# Recorded synthetic evaluation

Model: `qwen2.5-coder:3b`. Context: 4096 tokens; maximum output: 1024 tokens.

This is one run of seven seeded Python bugs per strategy on a CPU developer workstation. It is not a general accuracy estimate or a statistically significant comparison. Timings include ordinary background activity.

| Strategy | Verified / attempted | Verified fix rate | Median seconds |
| --- | --- | --- | --- |
| minimal | 4 / 7 | 57.1% | 25.97 |
| retrieval | 5 / 7 | 71.4% | 27.92 |
| diagnosis | 5 / 7 | 71.4% | 51.98 |
| full | 5 / 7 | 71.4% | 48.44 |

Failures include invalid model output, invalid patches and repair-budget exhaustion. They are retained in the denominator and raw records. A verified fix passed the same original failing test and the collected regression suite; it is not proof of full correctness.

All cases have known faulty locations. Code-ranking Recall@5/10 and MRR are 1.0 on these tiny fixtures; this trivial localization result should not be generalized to real repositories. The minimal strategy does not receive the retrieval ranking.

Exact aggregate usage is unknown because some invalid model responses were not captured before usage bookkeeping was hardened. At least 42 calls and 31,537 tokens were recorded. Electricity and hardware cost per fix are unmeasured.

Inspect [raw case records](results.jsonl), [configuration and runner image ID](experiment.json), [calculated summaries](summary.json) and [engine source hashes](engine-source-sha256.json). The independent boundary smoke recording is excluded from this comparison.

Reproduce with the backend stopped:

```powershell
.\.venv\Scripts\python scripts/evaluate.py --model qwen2.5-coder:3b --output benchmarks/results/my-experiment
```
