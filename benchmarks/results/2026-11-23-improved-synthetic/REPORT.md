# Updated pipeline: full synthetic comparison — 23 November 2026

The updated pipeline verified **18/28 attempts (64.3%)**, compared with **19/28
(67.9%)** in the original saved experiment. This run does **not** demonstrate an
accuracy improvement. All 28 unique case/strategy combinations completed; the ten
failed outcomes remain in `results.jsonl`.

| Strategy | Original verified | Updated verified |
| --- | --- | --- |
| Minimal | 4/7 | 4/7 |
| Retrieval | 5/7 | 5/7 |
| Diagnosis | 5/7 | 4/7 |
| Full | 5/7 | 5/7 |

| Case | Original verified | Updated verified |
| --- | --- | --- |
| aggregation | 1/4 | 3/4 |
| boundary | 4/4 | 4/4 |
| null-handling | 2/4 | 0/4 |
| off-by-one | 4/4 | 4/4 |
| regression-trap | 1/4 | 0/4 |
| validation | 3/4 | 3/4 |
| wrong-call | 4/4 | 4/4 |

The model remained `qwen2.5-coder:3b`; initial context 4096, output limit 1024,
temperature zero, timeout 180 seconds per call, full strategy up to two patch
attempts. The updated generation code permits one shared structured correction
per attempt; actual call limits/errors are recorded. The cases and test inputs
were unchanged. The updated run used one recorded immutable Docker runner image
ID throughout. No fixed/ground-truth patch was sent to the model.

Median runtime was **47.1175 seconds**, versus **37.3125 seconds** originally.
Summed updated case runtime: 1469.579 seconds. Updated usage was **48 calls and
52,618 tokens**, fully recorded. The original experiment recorded lower bounds of
42 calls and 31,537 tokens; exact original usage is unknown, so an exact usage
percentage comparison would be misleading.

Updated failures:

- Four `MODEL_OUTPUT_INVALID`: null-handling cited nonexistent source ranges;
  one bounded correction did not repair those responses. Eight rejected-response
  validation errors were recorded across these four runs.
- Three `PATCH_VALIDATION_ERROR`: regression-trap replacements had invalid Python
  indentation. The full workflow's second attempt also remained invalid.
- Three `RETRY_BUDGET_EXHAUSTED`: aggregation/minimal, regression-trap/retrieval,
  and validation/diagnosis did not repair the original failing test.

The verification gates rejected these outcomes; they are not verified fixes.
The summary's `valid_test_execution_rate` counts runs with a candidate verification
report. Runs rejected before candidate execution have no such report; that metric
must not be read as a Docker availability rate.

This is one run of seven tiny synthetic cases, with correlated strategy variants.
It is not a statistically significant accuracy comparison or a general-repository
success rate. The default full strategy's count stayed at 5/7, but its case-level
successes changed. More context and prompt retries did not consistently improve
the small model's decisions. The public held-out/model comparison is separate.

Artifacts: `experiment.json` records model digest, Ollama version, engine hashes,
initial limits, runner ID and platform; `results.jsonl` contains every attempt;
`summary.json` contains computed metrics. The original experiment is preserved at
`../2026-11-23-qwen2.5-coder-3b/`.

Reproduce with a new directory, running only one model job at a time:

```powershell
.\.venv\Scripts\python scripts/evaluate.py --model qwen2.5-coder:3b --output benchmarks/results/new-comparison
```
