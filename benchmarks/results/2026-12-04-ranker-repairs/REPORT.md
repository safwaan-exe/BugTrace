# Paired retrieval and repair evaluation

This experiment compares pure BM25 against the current BugTrace ranker on three
pinned `more-itertools` cases. These cases have verified local reproducers and
upstream-fixed controls. They are separate from the SWE-bench Lite localization
sample. Both arms use `qwen2.5-coder:3b`, a 4,096-token context, a 1,024-token
initial generation limit, a 180-second model-call timeout, and up to two
candidate attempts. The harness alternates which ranker runs first by case and
verifies that paired runs use identical settings and Docker images.

## Results

All three pairs met the comparison checks. All buggy controls reproduced a
failure, all pinned upstream fixes passed the same reproducers, and the selected
regression tests passed on both controls. Neither ranker generated a verified
fix on any of the three cases.

| Case | Pure BM25 | Current ranker |
| --- | --- | --- |
| `chunked_even` | `PATCH_VALIDATION_ERROR` | `RETRY_BUDGET_EXHAUSTED` |
| `ichunked` | `RETRY_BUDGET_EXHAUSTED` | `RETRY_BUDGET_EXHAUSTED` |
| `numeric_range` | `MODEL_OUTPUT_INVALID` | `MODEL_OUTPUT_INVALID` |

Mean engine duration was 333.1 seconds for BM25 and 346.4 seconds for the
current ranker. The individual runs varied substantially, so this small
sample does not establish a latency advantage. See [summary.json](summary.json)
for links to the raw attempts and paired settings.

The ranker changes what the model sees. An available target in retrieval output
may still be shortened by the prompt's evidence budget, or the model may choose
another function. The test verifier judges each submitted candidate against
the same reproducer and regression suite.

## Observed repair failures

- `chunked_even`: pure BM25 retrieved a target-line chunk at rank 5. Its proposed
  replacement matched two locations, so both proposals were rejected. The current
  ranker retrieved the target at rank 1 and produced testable candidates. Both put
  a negative-size check too late, after input consumption could occur, and left the
  zero-size behavior broken.
- `ichunked`: pure BM25's first ten chunks missed the target lines. The current
  ranker included them at rank 2. Both arms edited the adjacent `chunked` function
  instead of `ichunked`, and the reproducer still failed.
- `numeric_range`: both rankers retrieved the relevant methods. The first
  proposed replacement matched twice in each arm. On retry, each diagnosis
  cited the target hash line outside its supplied evidence. For the current
  ranker, only the beginning of the large class made it into the prompt, and
  the more specific method chunks were omitted.

The next experiment should test whether prioritizing smaller chunks for the
affected methods improves prompt coverage, and whether tying each replacement
to a cited source span helps avoid ambiguous matches and edits to the wrong
function. These three known failures can guide development. A new set of repair
cases should assess generalization after those changes.
