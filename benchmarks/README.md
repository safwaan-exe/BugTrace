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

## SWE-bench Lite localization baseline

From the repository root in PowerShell, with the project environment installed,
run:

```powershell
$output = ".bugtrace/swe-lite-localization-$(Get-Date -Format yyyyMMdd-HHmmss).json"
.\.venv\Scripts\python -m scripts.evaluate_swe_lite_localization --partition all --output $output
```

The command uses Hugging Face and GitHub, prints file hit counts and mean
reciprocal rank, and writes JSON to a new output path. Choose a different path
for each rerun. The [frozen manifest](swe-lite-localization.json) records the
selection rule, base commits, target files, and issue and patch fingerprints.
It keeps the three original cases for development and reserves six cases from
six repositories for held-out evaluation. Both groups come from the official
SWE-bench Lite `dev` split. Use `--partition development` when tuning and
`--partition held_out` for the final comparison. Avoid using held-out results
to choose ranking settings. The reference patch only supplies the target path.
The command does not execute repository code or measure repair success, and
does not require Docker or Ollama.

To compare the optional hybrid ranker on the development cases, start Ollama
and run the following from the repository root in PowerShell:

```powershell
.\.venv\Scripts\python -m pip install -e ".[hybrid]"
ollama pull nomic-embed-text
$output = ".bugtrace/swe-lite-hybrid-dev-$(Get-Date -Format yyyyMMdd-HHmmss).json"
.\.venv\Scripts\python -m scripts.evaluate_swe_lite_localization --partition development --embedding-model nomic-embed-text --candidates-per-ranker 32 --output $output
```

The report lists ranks and query times for pure BM25, current BugTrace ranking,
and hybrid BM25 + FAISS. Hybrid uses equal-weight reciprocal rank fusion with
constant 60. This command reranks the union of the top 32 chunks from each
baseline, at most 64 chunks per case. A target outside that union counts as a
miss. Omit `--candidates-per-ranker` for full-corpus search, which incurs higher
cold indexing cost. Source vectors are cached in `.bugtrace/embedding-cache` by source
revision, chunk contents, and local Ollama model digest. The report records cache
hits and vector indexing time separately from query time. Docker is unnecessary.

## Paired repair comparison

With Docker Desktop and Ollama running, run from the repository root:

```powershell
$output = ".bugtrace/ranker-repairs-$(Get-Date -Format yyyyMMdd-HHmmss)"
.\.venv\Scripts\python -m scripts.evaluate_ranker_repairs --output $output
```

This requires the verified local upstream caches from the public case evaluation.
It runs pure BM25 and the current ranker on the same three `more-itertools`
cases in alternating order. Both use `qwen2.5-coder:3b`, the full workflow,
two candidate attempts, and the restricted Docker verifier. Each arm reruns
the buggy and upstream-fixed controls. The summary counts a pair only when
the model digest, engine fingerprints, source, reproducer, request settings,
and Docker image match. A completed model failure still counts as an outcome.
The JSON files include candidate attempts, tests, and failure categories.

The December release evaluation uses the current ranker and the same model and
limits for three known cases and two fresh cases from `more-itertools`. The
fresh case manifests pin both source revisions and include independent
reproducers. Treat their results as a small fresh sample from one repository.
Run fresh controls before replaying each case, using a new output path for each
command.

```powershell
foreach ($case in @('more-itertools-split-empty', 'more-itertools-falsy-exception')) {
    .\.venv\Scripts\python -m scripts.test_public_case --case $case --controls-only --output ".bugtrace/release-controls/$case"
    if ($LASTEXITCODE -ne 0) { throw "Controls failed for $case" }
    .\.venv\Scripts\python -m scripts.replay_public_case --case $case --ranker current --model qwen2.5-coder:3b --context 4096 --max-tokens 1024 --timeout 180 --attempts 2 --output ".bugtrace/release-fresh/$case"
}
```

Keep each `result.json`, including runs that return exit code 1 because they
did not produce a verified fix.
