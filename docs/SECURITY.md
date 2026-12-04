# Security model

Repository code is never executed on the host by BugTrace. Only Git operations,
file reading, AST parsing, bounded diff construction, local HTTP and Docker
control run on the host. Git hooks/global config are disabled; URL/ref validation
prevents command injection. Symlink and submodule trees are rejected before
checkout. Checked-out files must stay inside a controlled run directory.

Docker runs as non-root with network disabled, read-only root and repository
mount, no capabilities, no inherited host environment, no-new-privileges,
1 CPU/512 MB/64 PIDs, disposable /tmp and wall/log limits. The container copies
the approved repository into its disposable workspace. Docker is not an absolute
security guarantee; keep Docker and the host patched. Do not use this service
as a public hostile-code execution service. Malicious Python tests can spoof
pytest behavior or structured output; reports are not cryptographic attestation.

Only source .py edits with safe relative paths and unique old-text matches are
accepted. Tests, config and harness files cannot be edited. Patch application
occurs only in disposable copies. Export requires explicit approval. No GitHub
push/PR operation exists. Review every export before applying it elsewhere.

API binds 127.0.0.1 by documented commands, validates Host and Origin, requires
a per-process token from a CORS-restricted handshake, and has no cookie credentials.
Add only trusted origins. Browser policies may prevent public HTTPS sites from
reaching loopback; use the local frontend. Never bypass this by exposing the API.

Local model endpoint is fixed to 127.0.0.1:11434. Tracing is disabled in code.
Model outputs and repository text are untrusted; structured references are
validated. Prompt injection cannot be completely prevented through instructions.
Source, evidence and logs are stored locally and may be sensitive. .bugtrace and
.env are ignored; no credentials or private repositories are supported.
