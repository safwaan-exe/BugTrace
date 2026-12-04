# BugTrace build status

## Release hardening — 4 December 2026

- Backend: 70 passed, 5 optional integration/sandbox checks skipped; Python lint passed.
- Webpack production compilation and static export passed. Turbopack failed in
  its PostCSS child process, including outside the sandbox; development and build
  commands now explicitly use the supported Webpack option.
- Added `BUGTRACE_E2E_STATIC=1` to run browser scenarios against `apps/web/out`.
  All five public scenarios passed against that export, including API connection,
  demo navigation, responsive views and benchmark export. The simple static server
  logged 404s for some Next.js segment-prefetch requests; tested navigation still
  passed. Hosting-specific navigation should be checked before publishing.
- Verification now records a baseline regression run and rejects candidates
  whose regression test collection adds or removes tests. Collection order may
  change. Invalid baseline regression reports stop before model generation.
- Follow-up live verification passed with local qwen2.5-coder:3b and Docker:
  run `09fe0d6ca4394dd7b65e7c1f2b9cb776` reached VERIFIED_FIX in 49.812 seconds.
  The production-export browser test passed in 59 seconds, including streaming,
  failing-test repair, regressions, saved history and approval-gated export.
  Connection assertions now allow 15 seconds, exceeding the client's 10-second
  request deadline; Docker/Ollama readiness probes can exceed Playwright's
  default five-second assertion window. This is a seeded repair, not an upstream
  benchmark success.

## Historical verification — 23 November 2026

The local repair pipeline now runs with real Ollama inference and restricted
Docker execution. The earlier Docker and public GitHub access blockers are
resolved. This is a supported local Python/pytest application, not a claim that
all repositories can be repaired or that passing tests proves correctness.

## Current checks

Latest setup refresh: the new setup script installed locked dependencies and
rebuilt the Linux runner successfully. Readiness passed; the current backend
suite with Docker enabled reports **68 passed, 2 optional checks skipped**.
Frontend unit tests (8), public browser scenarios (5), types, lint and production
build passed. The table below also retains earlier broader verification.
After the repair-context/correction changes, the real model browser test passed again: seeded
failure, generated repair, Docker verification, saved history and approved export
(one test; approximately 1.4 minutes including service startup).

The updated repair pipeline's complete synthetic evaluation produced **18/28
verified fixes**, compared with **19/28** originally. Median runtime increased
from 37.3125 to 47.1175 seconds. This run does not demonstrate an accuracy gain.
The full strategy remained at 5/7, with different case-level successes.
See [the complete comparison](../benchmarks/results/2026-11-23-improved-synthetic/REPORT.md)
and [implementation/evaluation details](REPAIR_IMPROVEMENTS.md). All failures and
the unchanged original experiment are retained.

A genuine upstream `more-itertools` historical bug now has a reproducible CLI
test and passing fixed-revision control. The tested local model failed to repair
it in both recorded configurations; the verifier rejected both outcomes.
See [the upstream case report](../benchmarks/results/2026-11-23-more-itertools/REPORT.md)
and [current execution instructions](TESTING.md). Do not describe this case as a
successful real-repository repair.

The [completed four-case/two-model public comparison](../benchmarks/results/2026-11-23-public-comparison/REPORT.md)
produced **0/4 verified repairs for qwen2.5-coder:3b** and **0/4 for phi3:mini**.
Qwen produced incorrect/rejected candidates; Phi-3's final outcomes were generation
timeouts. GitHub rate limiting interrupted two evaluations; verified local caches
completed those cases without changing the repair engine. Original infrastructure
failures remain recorded separately. A host clock discontinuity affects one replay's
timing, so no cross-model speed conclusion is claimed. These results do not establish
reliable real-repository repair performance.

| Check | Actual result |
| --- | --- |
| Current backend, with Docker enabled | 68 passed, 2 optional standalone GitHub/Ollama checks skipped |
| Real sandbox restriction probes | Non-root, read-only mounts/root, network disabled, CPU/RAM/PID limits, wall timeout passed |
| Public GitHub clone and exact commit pinning | Passed |
| Frontend unit tests | 8 passed |
| TypeScript | Passed, including route type generation |
| Full live browser flow | 1 passed after pipeline changes with real Ollama + Docker; events, tests, history and approved export verified |
| Public browser scenarios | 5 passed, including recorded chart rendering, filters and JSONL export |
| Production static export | Passed on Next.js 16.4.6; all primary routes, sample run and 404 exported |
| npm dependency audit | Compatible Next.js patch applied; npm reported 0 vulnerabilities |

The separate Ollama-only test remains opt-in; the live browser flow exercises
actual generation, citation checks, source edits and Docker verification together.
Do not count optional skips as passes. Upstream Python deprecation warnings remain.

## Real repair and experiment evidence

- The recorded boundary repair reproduced one failing test, generated a patch
  with local qwen2.5-coder:3b, passed the same original test, and passed both
  collected regression tests. Duration: 47.813 seconds. No test/config edits.
- The comparison ran 7 cases × 4 strategies: 28 attempts, 19 verified and 9 failed.
- Minimal context: 4/7 verified. Retrieval: 5/7. Separate diagnosis: 5/7.
  Full test-guided workflow: 5/7. Overall median wall time: 37.3125 seconds.
- A full-workflow regression-trap attempt rejected an invalid patch and repaired
  the case on its second attempt. Failed repairs remain in the raw records.
- These are single runs of a tiny synthetic suite on a developer CPU machine.
  They do not establish general accuracy, comparative superiority, or statistical
  significance. Retrieval ranking metrics are trivial on these small cases.
- Historical invalid model responses in this experiment did not persist usage.
  Aggregate exact usage is unknown; 42 calls and 31,537 tokens were captured.
  Summaries use null for unknown totals, and the UI marks captured lower bounds.
  Future invalid responses now retain provider usage when available.

Raw evidence and configuration:

- benchmarks/results/2026-11-23-boundary-smoke/
- benchmarks/results/2026-11-23-qwen2.5-coder-3b/

The main experiment includes model/context/output limits, Docker image ID,
platform details, per-case source fingerprints, events, patches, test logs,
failures and source hashes for the engine used during collection. The boundary
smoke recording is separate from the 28-attempt comparison.

## Changes made during verification

1. Installed the missing WSL component and restarted Docker Desktop. The engine
   now reports Linux. No additional distribution/model was downloaded by BugTrace.
2. Fixed the runner's non-root permission error by creating an owned disposable
   directory inside the restricted tmpfs. Repository and root mounts remain read-only.
3. Added real sandbox probes and a reproducible sequential evaluation CLI.
4. Added allowlisted builtin:// case identifiers and a Run included example UI
   action. Browsers cannot select arbitrary host paths.
5. Replaced expected demo output with validated prerecorded model/container results.
   Added recorded logs, environment, timeline and downloadable artifacts.
6. Bundled actual comparison results for backend-free benchmark exploration.
7. Preserved usage on invalid model responses, marked historical missing totals
   honestly, and excluded remote/cloud model entries from local model selection.
8. Added CI configuration, stronger ignore rules and contribution/security guides.
   GitHub-hosted CI is configured but has not run because nothing was uploaded.
9. Added route generation to type checking so a fresh checkout needs no pre-existing
   .next cache. Updated the unit test environment for browser ResizeObserver.
10. Verified real chart bar geometry, added an attempted/verified legend, and
    disabled unnecessary chart animations so recorded results render immediately.
11. Wired validated engine environment defaults into run requests and the
    workspace handshake; default UI context/output/timeout are CPU-oriented.

The additional public-chart browser test initially used an exact-label locator
that did not match the browser's native select control; it was corrected to use
the accessible combobox role and all five public scenarios then passed. The
real model flow passed separately and was not rerun for the locator-only fix.

## Supported scope and remaining limits

- Standard-library + pytest Python projects compatible with the trusted runner.
  Dependency-heavy environments, private repositories, symlinks/submodules and
  arbitrary shell commands remain unsupported and fail safely.
- Docker is an additional isolation layer, not hostile-code-proof attestation.
  A malicious repository can attempt to spoof pytest behavior or reports.
- Models can produce invalid or unsuccessful repairs; outcomes remain explicit.
  Missing infrastructure never enables host execution or a cloud fallback.
- Cancellation takes effect between Git/model calls and during test execution.
  Interrupted processes require a new run; unsafe process resumption is disabled.
  Batch benchmark cancellation is not implemented.
- Costs are unmeasured. No free unlimited inference/hosting claim is made.
- Static arbitrary run links use /runs/?id=...; /runs/sample/ is the exported sample.
  Browser HTTPS-to-loopback policies can require the local frontend.
- No Python dependency security-audit service was run; npm audit covers JavaScript.
- No GitHub repository, push, PR or hosted deployment was created in this phase.

The earlier implementation report is preserved in BUILD_HISTORY_2026-10-28.md.
