# Frozen evaluation source

This snapshot contains the engine, evaluation scripts, case definitions, locked
Python dependencies and Docker runner source used by the updated evaluations.
`manifest.json` records SHA-256 for all 28 files. The engine hashes were checked
against `../2026-11-23-improved-synthetic/experiment.json` when this snapshot was
created. The public comparison records the same engine fingerprint per run.
Git attributes preserve these snapshot bytes without newline conversion, keeping
the recorded checksums meaningful when the project is cloned on another OS.
The cache-replay helper was added after GitHub rate limiting interrupted the
comparison. It verifies cached inputs and uses the existing prepared-input engine
path; the archived repair engine itself remained unchanged.

For reproducing this engine version, restore these relative paths into a disposable
copy of the BugTrace project, install the recorded dependencies, and use the same
local model digest and runner image ID from the experiment metadata. The snapshot
is the backend/evaluation portion of the project, rather than a complete frontend
distribution. Model binaries and Docker image layers are not bundled.

Source recovery and exact input/configuration provenance do not guarantee identical
model output across hardware or Ollama versions. The original earlier experiment's
raw results remain separate; this snapshot represents the updated pipeline only.
