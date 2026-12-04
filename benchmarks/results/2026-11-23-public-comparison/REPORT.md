# Frozen pipeline: public historical bugs — 23 November 2026

Neither tested model produced a verified repair on the four selected public cases.
This evaluation does **not** establish reliable real-repository repair capability
or justify recommending one model as more accurate.

| Case | qwen2.5-coder:3b | phi3:mini |
| --- | --- | --- |
| all_unique falsey key | RETRY_BUDGET_EXHAUSTED | MODEL_TIMEOUT |
| chunked_even chunk sizes | RETRY_BUDGET_EXHAUSTED | MODEL_TIMEOUT |
| ichunked chunk sizes | RETRY_BUDGET_EXHAUSTED | MODEL_TIMEOUT, cached replay |
| numeric_range huge equality/hash | MODEL_OUTPUT_INVALID | MODEL_TIMEOUT, cached replay |

Qwen: **0/4 verified**, including 0/3 on the additional held-out cases. Its first
three cases each produced two candidates that left the original reproducer failing.
The numeric_range response failed structured-output/evidence validation before a
candidate was executed. These are failed repair outcomes.

Phi-3: **0/4 verified**, including 0/3 held-out cases, with all final outcomes
classified **inconclusive** because generation timed out. Its cached ichunked run
did produce a first candidate, which failed the original tests, before the second
proposal timed out. Timeouts are not proof that the model would produce an
incorrect patch given more resources; they show no verified repair under this
configuration and execution environment.

## Inputs and acceptance criteria

Both models used the same configured context 6144, initial output limit 2048,
300-second per-call HTTP timeout, temperature zero, full strategy, and two patch
attempts. A shared structured correction may add one call per generation; explicit
truncation can expand output/context within the documented caps. Actual limits,
usage and errors are retained per call. A call timeout is not a whole-run deadline.

Each case pins a real buggy/fixed Git revision from more-itertools and adds an
independently authored, separately hashed reproducer. The fixed source and expected
patch were never supplied to the model. Effective runs were audited against the
same frozen engine fingerprint, source revisions, reproducer hashes, model digests,
configured limits and test-report validity rules.

Every effective run passed its control checks: the buggy revision reproduced a
valid failure; the upstream fixed revision passed the same reproducer; both passed
their selected existing upstream regression class. Tests executed only in the
restricted Docker runner. The classes were AllUniqueTests, ChunkedEvenTests,
IchunkedTests, and NumericRangeTests. This does not claim the entire upstream suite
passed. The verifier correctly withheld VERIFIED_FIX for every model run.

The original all_unique case was used during development. The other three cases
were held out from model-feedback tuning of this engine version. They are from one
project, including two related chunk-size bugs, and are not a statistically
independent benchmark or a claim about unseen model training data.

## GitHub interruption and cached completion

Unauthenticated GitHub API rate limiting interrupted Phi-3's ichunked model checkout
and numeric_range control setup. Those original infrastructure failures remain in
`summary.json` and the original `model-2/` artifacts. They are not counted as model
reasoning failures.

The two missing model evaluations were completed separately under `replays/` using
previously fetched local sources. The replay helper verified exact Git HEAD/origin,
clean tracked content, absence of extra files/symlinks, and exact reproducer bytes,
then reran both Docker controls. It used the existing prepared-input engine path;
the repair engine and model limits were unchanged. No GitHub requests were needed.

Replay `commit` values remain explicitly prefixed `synthetic:` because they are
prepared-input content fingerprints. The verified real SHA is recorded separately
as `upstream_commit` and `cached_upstream_commit`; `source_mode` labels the replay.
`resolved-summary.json` joins the eight effective outcomes and preserves references
to the two original interrupted records, rather than overwriting them.

## Timing and usage limitations

A host wall-clock discontinuity occurred during the cached Phi-3 ichunked run. A
generation call recorded 26,534.89 seconds and the run recorded 27,257.907 seconds,
spanning that interruption. These values are retained but must not be used to rank
model speed. Cached preparation also excludes checkout network time. No controlled
cross-model latency conclusion is claimed.

Timed-out calls have unknown provider token counts; absent counts are not zero.
Use recorded responses as captured usage only. More time, different context
packing, or another model would require a new recorded experiment, not relabeling
these results as successes.

## Reproduction and remaining work

Online comparison, using a new directory:

```powershell
.\.venv\Scripts\python scripts/evaluate_public.py --cases more-itertools-all-unique more-itertools-chunked-even more-itertools-ichunked more-itertools-numeric-range --output benchmarks/results/new-public-comparison
```

Replay a previously validated cache, using a new directory:

```powershell
.\.venv\Scripts\python scripts/replay_public_case.py --case more-itertools-ichunked --model phi3:mini --output .bugtrace/new-cached-replay
```

See the [source snapshot](../2026-11-23-pipeline-snapshot/README.md),
[synthetic comparison](../2026-11-23-improved-synthetic/REPORT.md),
[case definitions and upstream license](../../upstream/README.md), and
[implementation/testing guide](../../../docs/REPAIR_IMPROVEMENTS.md).

The evidence supports further work on constrained citation generation, preserving
valid Python indentation in edits, and packing complete relevant methods instead
of spending the context budget on large overlapping class chunks. Model/resource
selection also needs measurement. Those are remaining reliability gaps; the
completed changes and passing application tests do not resolve them.
