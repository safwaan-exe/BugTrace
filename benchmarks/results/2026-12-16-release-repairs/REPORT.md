# Release repair evaluation

The December 16 release evaluation ran the current BugTrace ranker against
three known bugs and two fresh cases from `more-itertools`. Each case pins the
buggy and fixed source revisions. The verifier ran the same reproducer and
regression selection on both revisions before presenting the buggy checkout
to the model. The two fresh case manifests were frozen before their first
model runs.

All runs used local `qwen2.5-coder:3b`, a 4,096-token context, a 1,024-token
initial generation limit, a 180-second timeout per model call, and up to two
patch attempts. The same restricted Docker runner verified the candidates.

## Known cases

| Case | Outcome |
| --- | --- |
| `chunked_even` | The first candidate left a failing test. The second repeated the same patch and skipped Docker verification. |
| `ichunked` | Both proposed replacements failed uniqueness validation within their specified spans. |
| `numeric_range` | The first candidate left a failing test. The second failed replacement validation within its specified span. |

**Known set: 0/3 verified fixes.** Two cases reached candidate execution. The
evaluation counts a fix only after the reproducer and regression selections pass.

## Fresh cases

| Case | Outcome |
| --- | --- |
| [`split_*` with empty input](../../upstream/more-itertools-split-empty/case.json) | Both proposals failed replacement validation in `more_itertools/more.py` at lines 1604–1611. |
| [Falsy custom exception](../../upstream/more-itertools-falsy-exception/case.json) | Both proposals failed replacement validation in `more_itertools/more.py` at lines 3688–3690. |

**Fresh set: 0/2 verified fixes.** Both runs stopped at patch validation. Across
the five cases, each buggy revision reproduced its failure and each upstream
fix passed the corresponding reproducer. The selected regression tests passed
on both controls. The engine source fingerprints, model digest, generation
settings, and Docker image matched across all five runs. This release measures
repair quality within one upstream repository.
