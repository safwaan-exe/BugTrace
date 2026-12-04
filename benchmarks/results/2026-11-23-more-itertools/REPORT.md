# Real upstream bug evaluation — 23 November 2026

Repository: https://github.com/more-itertools/more-itertools
Provenance: https://github.com/more-itertools/more-itertools/pull/1311

Buggy commit: `0fcdde9cce8bfdc3ba5e84711a990a32b74564a4`.
Fixed control: `c0ede7fcd50340170bc7f428b7b658f6e767a34c`.
BugTrace adds a separately hashed reproducer; it is not upstream tracked content.
All repository test execution was inside the restricted Docker runner.

Both experiments established a genuine failing baseline and a passing upstream
fixed control. The existing `AllUniqueTests` class passed: five tests on the buggy
revision and six on the fixed revision (which adds its own regression test).
The fixed source and expected patch were not supplied to the model.

| Model | Context / output limit | Outcome |
| --- | --- | --- |
| qwen2.5-coder:3b | 4096 / 1024 | MODEL_OUTPUT_INVALID; proposal consumed its full 1024-token allowance |
| qwen2.5-coder:3b | 6144 / 2048 | RETRY_BUDGET_EXHAUSTED; first edit did not match source uniquely, second left the original test failing |

The larger-budget run took 339.203 seconds, made four recorded model calls, and
used a 300-second timeout per call and two patch attempts. Its candidate changed
duplicate handling inside the loop while leaving the faulty key selection intact.
BugTrace correctly refused to report a verified repair. This is evidence of the
verifier catching an incorrect model patch, not evidence that the model repaired
this real bug. Two configurations on one case do not establish an accuracy rate.

Raw records: `default-budget.json` and `larger-budget.json`, including commands,
reports, logs, model calls, citations, candidate diff, failures and events.

Environment limitation: the setup refresh rebuilt the mutable runner image tag
while the larger-budget model was generating. Its initial image ID describes the
controls; the later verification used the rebuilt tag. Do not treat that run as a
single-image reproduction. Subsequent runner reports now resolve and record the
immutable image ID used for each container. Complete setup before starting runs.

Re-run from the project root (use a new output directory):

```powershell
.\.venv\Scripts\python scripts/test_public_case.py --output .bugtrace/public-default
.\.venv\Scripts\python scripts/test_public_case.py --context 6144 --max-tokens 2048 --timeout 300 --output .bugtrace/public-larger
```

Expected success criterion is `VERIFIED_FIX`, unchanged original test collection,
and passing selected upstream regression tests. A failed model repair exits 1 and
must remain classified as a failure. See `docs/TESTING.md` for setup and app checks.
