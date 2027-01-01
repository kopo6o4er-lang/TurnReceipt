# Changelog

## 1.0.0rc2 — automatic run/check mode

- Opt-in one-command Codex task and evidence report, with a reusable named-check configuration.
- Capture a bounded JSONL stream without a raw trace file, hidden stdout/stderr, trusted native executable resolution, read-only default, explicit workspace write.
- Nonzero Codex exit never returns verified evidence, even when the emitted trace looks successful.
- Existing manual trace CLI and report formats retained. Run-mode integration tests use a simulated Codex process; real Codex CLI compatibility remains unverified.

## 1.0.0rc1 — first release candidate

- Checks explicit Codex CLI JSONL input and only the latest completed turn.
- Verifies exact command completions with exit code zero, reports missing,
  failed, or stale checks after recorded file changes.
- Optional ordered checks and mandatory matched starts.
- Privacy-minimized text, JSON, Markdown and standalone HTML output.
- UTF-8 BOM support, bounded regular-file input, strict JSON, duplicate event
  rejection, and conservative invalid-trace behavior.
- Packaged installable Python CLI, no runtime dependencies.
- Local synthetic regression suite; real CLI integration is pending.
