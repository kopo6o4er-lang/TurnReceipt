# Security and privacy

TurnReceipt is not a sandbox or a cryptographic attestation tool. It does not
execute logged commands, access Codex session folders, call a model, or upload
data. It cannot establish that an input trace is authentic or that a passing
command actually tested the intended behavior.

Treat raw traces as sensitive by default, including when they come from trusted
projects. Share only minimized reports after checking explicit labels for
private details. Run untrusted code in an appropriate isolated environment.

If you discover a vulnerability, use GitHub's private vulnerability reporting
when enabled, or request a private reporting channel without disclosing secrets
or raw traces in a public issue. Do not post exploit data in a public issue.
