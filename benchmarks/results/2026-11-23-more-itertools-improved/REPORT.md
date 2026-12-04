# Intermediate development run — 23 November 2026

This is a failed intermediate run, not the final frozen-pipeline comparison.
It used whole-identifier retrieval, baseline failure context, bounded structured
output correction, and previous-edit feedback. A subsequent seeded browser test
exposed citation confusion; explicit allowed citation triples and more precise
correction messages were added afterward. Engine fingerprints distinguish versions.

Configuration: qwen2.5-coder:3b, context 6144, output limit 2048, timeout 300 seconds
per call, two patch attempts, temperature zero. Duration: 268.719 seconds.

Both buggy/fixed upstream controls passed their expected outcomes. Retrieval
ranked `all_unique` first. The model produced two syntactically valid unique edits
inside duplicate-handling logic, while leaving the faulty key-selection condition
unchanged. The original reproducer failed on both candidates.

Final category: **RETRY_BUDGET_EXHAUSTED**. No verified repair was produced.
There were four model calls, with no structured-response correction needed.
The raw `result.json` retains input fingerprints, controls, context, evidence,
patches, usage, test reports and events. Runtime checkouts/state are ignored by Git.

The original larger-budget baseline also failed (339.203 seconds), but these single
runs do not establish a speed improvement or reliable model accuracy. See the final
public comparison for the frozen version and additional held-out cases.
