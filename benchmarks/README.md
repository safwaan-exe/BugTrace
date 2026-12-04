# Reproducible synthetic suite

The seven cases in manifest.jsonl have immutable test files, source locations,
expected source edits and fixed failing pytest selectors. Expected edits are
ground truth for fixture validation and are never supplied to the model.

Connect the engine in /benchmarks, choose an installed model, and run an
experiment. The harness executes all seven cases under four strategies and
persists every case (including environment failures) in SQLite. Export JSONL
from the lab. The static lab can replay a saved local experiment with explicitly
labeled measurements. Raw records and configurations are under results/.

Minimal uses the first source symbol (sorted by path and line), without retrieval
ranking. Retrieval uses hybrid evidence in one proposal call. Diagnosis adds a
separate hypothesis-generation call with validated citations before patching.
Full adds up to two feedback repair attempts, including invalid patch and
regression feedback. All strategies use the same typed output contract and
verification criteria. This supports retrieval, diagnosis and retry ablations;
measure actual saved outcomes before drawing conclusions. An unstructured-output
baseline is not included.

Recall@k: fraction of ground-truth cases with a matching path and encompassing
line range in the first k chunks. MRR: mean reciprocal first relevant rank,
zero for misses. Top-1: fraction whose first chunk is relevant. These use all
cases with known locations, including missing retrieval output as zero.

Verified fix, regression failure, valid candidate execution and inconclusive
rates use all attempted cases. Median wall time includes every recorded case.
No skips or collection errors qualify as valid execution. Model tokens are
provider-reported; unavailable counts stay unknown in individual artifacts.
Cost is null because electricity and amortized hardware costs are not measured.
Passing these tests is not proof of general correctness.

The recorded 23 November comparison verified 19 of 28 case/strategy attempts.
Its complete results, failures and limitations are in
[the recorded report](results/2026-11-23-qwen2.5-coder-3b/REPORT.md).
Some historical invalid model responses lacked captured usage. Exact aggregate
calls/tokens are null in the summary; known_model_calls and known_tokens are
captured lower bounds. The UI marks them with ≥. Current provider bookkeeping
retains usage even if response schema/citation validation subsequently fails.

Docker and a prebuilt runner are required to execute fixtures. The recorded
boundary smoke test powers the public demo; it is separate from the 28-case
comparison so it cannot inflate that comparison's denominator. results/ is
reserved for exported measurements, not manually authored performance numbers.

Reproduce with the backend stopped:

```powershell
.\.venv\Scripts\python scripts/evaluate.py --model qwen2.5-coder:3b --output benchmarks/results/my-experiment
```

The output directory must be new. Defaults use a 4096-token context, 1024-token
generation limit, 180-second generation timeout, and a two-attempt full-workflow
budget. The exact configuration, model name, platform and Docker image ID are
saved in experiment.json. All outcomes go to results.jsonl; summary.json is
calculated directly from those rows. The local database keeps the same records.

Use `scripts/package_benchmarks.py <experiment-directory>` to bundle saved
synthetic results for static viewing. Use `scripts/record_demo.py <results.jsonl>`
only with a genuinely verified boundary run; it validates the reports, citations
and patch against the bundled source before writing the prerecorded demo.
