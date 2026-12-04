# Repair pipeline improvements — 23 November 2026

The previous implementation treated `unique` as an exact symbol match inside
`all_unique`, omitted the reproduced failure from model requests, and stopped on
the first invalid JSON response. Retry prompts omitted the rejected source edits.

The updated pipeline:

- Recognizes complete Python identifiers and prioritizes structural matches
  (traceback locations, exact identifiers, file paths) over lexical overlap.
- Supplies a bounded baseline assertion/traceback excerpt and collected test names
  to diagnosis and patch generation. Full Docker logs remain in the run artifact.
- Allows one shared correction retry across diagnosis and proposal generation.
  Invalid schemas/citations receive a concise correction request. An explicit
  truncation signal doubles the output allowance, capped at 8192 tokens, and
  expands context headroom, capped at 32768. Initial settings and actual per-call
  limits, provider usage, truncation reason and validation errors are recorded.
- Supplies the previous edits, bounded diff and failure/validation error on patch
  retries. Every candidate starts from the original checkout. Source snippets
  are bounded to fit the request; citations must match the supplied snippets.
- Keeps repository tests/configuration immutable and requires the original
  failing collection and selected regression suite to pass inside Docker.

These changes do not guarantee a correct repair. Input text, source and test logs
remain untrusted data, and no cloud model fallback is used.

The completed synthetic comparison verified **18/28**, versus **19/28** originally.
Median runtime increased from 37.3125 to 47.1175 seconds. The implementation changes
therefore did not demonstrate a repair-accuracy improvement in this run. See the
[complete results, case-level changes and limits](../benchmarks/results/2026-11-23-improved-synthetic/REPORT.md).
The [completed public comparison](../benchmarks/results/2026-11-23-public-comparison/REPORT.md)
produced no verified repair for either model: Qwen had rejected/incorrect candidates,
while Phi-3's final outcomes were generation timeouts. GitHub rate-limit failures
were retained separately and the interrupted cases completed from verified cache.

## Evaluation procedure

Complete setup before running jobs; do not rebuild Docker images during a run.
Run model jobs sequentially. Use a new output directory for every experiment.

```powershell
.\scripts\check.ps1 -Live

.\.venv\Scripts\python scripts/test_public_case.py --context 6144 --max-tokens 2048 --timeout 300 --output .bugtrace/improved-development

.\.venv\Scripts\python scripts/evaluate.py --model qwen2.5-coder:3b --output benchmarks/results/my-improved-synthetic

.\.venv\Scripts\python scripts/evaluate_public.py --output benchmarks/results/my-held-out-comparison
```

The public comparison defaults to the installed models `qwen2.5-coder:3b` and
`phi3:mini`, each with context 6144, initial output limit 2048, 300-second call
timeout, temperature zero and two patch attempts. Every model failure is retained;
a completed evaluation does not mean every repair succeeded.

The three additional cases are held out from model-feedback tuning; their model
runs start only after the implementation is frozen:

| Case | Reproduced failure | Upstream provenance |
| --- | --- | --- |
| chunked_even | Zero/negative chunk sizes and input consumption | [PR #1342](https://github.com/more-itertools/more-itertools/pull/1342) |
| ichunked | Zero/negative lazy chunk sizes and input consumption | [PR #1305](https://github.com/more-itertools/more-itertools/pull/1305) |
| numeric_range | Equality/hash overflow above sys.maxsize | [PR #1345](https://github.com/more-itertools/more-itertools/pull/1345) |

Each case records exact buggy/fixed commits and a separately hashed independent
reproducer. The fixed source and expected patch are controls only, never model
inputs. Every upstream test executes in the restricted Docker runner. Relevant
upstream regression classes are selected explicitly; the entire project suite is
not claimed to have passed. Disposable checkouts/state stay under `.bugtrace`.

These are held out from implementation tuning, not a statistically independent
benchmark: all three are from one project, and two concern related chunk-size
behavior. Do not infer cross-repository accuracy or superiority from this sample.
Model output may vary across runs and hardware even with temperature zero.

Raw artifacts include configuration, engine fingerprints, Ollama version/model
digest, image IDs, evidence, attempts, test reports and failures. The older results
are preserved unchanged for comparison. Results from this execution are summarized
in the dated reports under `benchmarks/results` after evaluation completes.
The [frozen engine snapshot](../benchmarks/results/2026-11-23-pipeline-snapshot/README.md)
also retains source/configuration files matching the evaluated engine hashes.

## Replaying previously fetched cases without GitHub API access

If a completed online control run already populated `.bugtrace/public-cases`,
the following command can reuse its verified source without GitHub requests:

```powershell
.\.venv\Scripts\python scripts/replay_public_case.py --case more-itertools-ichunked --model phi3:mini --output .bugtrace/my-cached-replay
```

The helper checks exact upstream commits/origin, clean tracked content, absence
of extra files/symlinks, and exact added reproducer bytes. It reruns both buggy
and fixed controls in Docker before asking the local model for a repair. A missing
or modified cache is rejected. It does not create or fetch a cache.

Cached replays use the engine's existing prepared-input path, whose `commit` field
is a `synthetic:` content fingerprint. The verified real Git SHA is recorded
separately as `upstream_commit`/`cached_upstream_commit`, and `source_mode` explicitly
labels the replay. This avoids misrepresenting the preparation method. Compare
model outcomes under the same limits, while accounting for the lack of checkout
network time in replay wall durations. Original interrupted records remain saved.
