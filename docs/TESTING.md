# Testing BugTrace with Docker and a real upstream bug

Run all commands from the BugTrace folder in PowerShell. Docker Desktop must be
running in Linux container mode; Ollama must be running with the selected model
already installed. This machine has `qwen2.5-coder:3b`. No model download is needed.

## 1. Install or refresh dependencies

```powershell
.\scripts\setup.ps1 -BuildRunner
```

This installs Python packages from `requirements.lock.txt`, the editable local backend,
Node packages from `package-lock.json`, and builds `bugtrace-runner:local`.
Use this after dependency/runner changes or on a new machine. It needs internet.
It does not install Docker, modify WSL, or download models.
Finish setup before starting a repair; do not rebuild the runner during a job.

## 2. Check local readiness

```powershell
.\.venv\Scripts\python scripts/doctor.py --model qwen2.5-coder:3b
```

Every item must say PASS, ending in `READY for live checks`. This verifies tools,
backend packages, frontend dependencies, the running Linux engine, runner image,
and installed local model. It does not claim the model can repair a bug.
If Docker fails, start Docker Desktop and check `docker info` and `wsl --status`.
If Ollama fails, start its app or `ollama serve`; avoid a second server if running.

## 3. Run automated application checks

Stop manually started frontend/backend servers before browser checks, so Playwright
can start its own isolated services. Do not run another debugging job concurrently.

```powershell
# Backend, real Docker tests, lint, types, frontend tests, production build:
.\scripts\check.ps1 -Docker

# Also test browser flows and real model generation, verification and export:
.\scripts\check.ps1 -Live

# Include the genuine public-repository repair described below:
.\scripts\check.ps1 -Live -PublicCase -Model qwen2.5-coder:3b
```

Without switches, `check.ps1` checks code/build without requiring Docker or Ollama.
`-Browser` adds UI tests without model inference. The script stops at the first
failure, restores its temporary environment settings, and saves readiness/JUnit
reports under `.bugtrace/checks/<timestamp>/`. Skipped optional tests are not proof
that a service works. The final line lists which checks were selected.

## 4. Test a real historical bug in an active repository

Repository: [more-itertools](https://github.com/more-itertools/more-itertools).
The case comes from [upstream PR #1311](https://github.com/more-itertools/more-itertools/pull/1311).
The project was active in November 2026 when this case was selected. We use an
older pinned revision containing the actual bug, rather than expecting today's
HEAD to contain it.

Bug: `all_unique` ignores a callable normalization key if its `__bool__` returns
False. Case-folding `['A', 'B', 'C', 'b']` must detect the duplicate B/b.

```powershell
.\.venv\Scripts\python scripts/test_public_case.py --model qwen2.5-coder:3b --output .bugtrace/my-public-test
```

Use a new output directory for each run. This command:

1. Fetches buggy commit `0fcdde9cce8bfdc3ba5e84711a990a32b74564a4`.
2. Adds an explicitly identified BugTrace reproducer and requires a real test failure.
3. Runs the existing upstream `AllUniqueTests` regression class.
4. Fetches fixed commit `c0ede7fcd50340170bc7f428b7b658f6e767a34c` as a control
   and requires both the same reproducer and upstream regression class to pass.
5. Starts a fresh buggy checkout and asks the local model for its own repair.
   The fixed source and expected patch are never sent to the model.
6. Requires the unchanged reproducer and selected upstream regression tests to
   pass on the model candidate before reporting `VERIFIED_FIX` and exit code 0.

All upstream tests run inside the restricted, network-disabled Docker runner.
GitHub access is needed only for fetching. No upstream code runs on the host, and
no repository is pushed or modified remotely. CLI state is isolated from the API.
The reproducer is an added test, not an upstream tracked file; its hash is recorded.
The selected regression class covers this function; this is not the entire upstream
suite or proof that every possible input is correct.

Inspect `<output>/result.json`: control reports, exact commits, reproducer hash,
runner image ID, model/configuration, citations, proposed diff, attempts, token
usage, Docker logs and final status are preserved. Failed repairs exit nonzero and
remain recorded. A working setup can still produce `MODEL_OUTPUT_INVALID`,
`PATCH_VALIDATION_ERROR`, or `RETRY_BUDGET_EXHAUSTED`: those are model failures,
not successful fixes. `TEST_EXECUTION_FAILURE` means verification was inconclusive.

The original recorded `qwen2.5-coder:3b` runs **did not repair this real bug**. The default
1024-token run returned invalid structured output. A separate 2048-token run
rejected one invalid edit, then produced a patch that left the reproducer failing.
See the [honest evaluation report](../benchmarks/results/2026-11-23-more-itertools/REPORT.md).
This case therefore currently checks failure detection rather than demonstrating
a successful real-repository model repair. To try the larger recorded budget:

```powershell
.\.venv\Scripts\python scripts/test_public_case.py --context 6144 --max-tokens 2048 --timeout 300 --output .bugtrace/public-larger
```

The [updated pipeline and comparison guide](REPAIR_IMPROVEMENTS.md) describes
whole-identifier retrieval, baseline failure context, bounded output correction,
and evaluation on three further historical bugs with two installed models.
The [completed comparison report](../benchmarks/results/2026-11-23-public-comparison/REPORT.md)
records no verified public repair for either model under the tested settings.
Timeouts and GitHub access failures are distinguished from tested incorrect patches.
The guide also documents verified-cache replays when GitHub API access is unavailable.

To check only reproducibility without invoking a model:

```powershell
.\.venv\Scripts\python scripts/test_public_case.py --controls-only --output .bugtrace/public-controls
```

## 5. Use the workspace manually

In one terminal:

```powershell
.\scripts\start-backend.ps1
```

In another:

```powershell
npm run dev
```

Open [the workspace](http://localhost:3000/workspace), click **Connect local engine**,
select `qwen2.5-coder:3b`, and click **Run included example**. Wait for the final
status; inspect the failing baseline, model patch, passing original test and
regression report. Approve export only after reviewing the patch. Reload the run
to check persistence. The public upstream case uses the CLI above because its
added reproducer is packaged locally rather than present at the upstream commit.

Reproducibility means the inputs, commits, commands, limits and evidence are
recorded. Model output can vary across runs, Ollama versions and hardware even
with temperature zero. A verified example does not establish an overall success rate.
