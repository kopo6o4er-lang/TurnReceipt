# Changelog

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
