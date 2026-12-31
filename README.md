# TurnReceipt · 1.0 release candidate

A zero-dependency, local evidence checker for Codex CLI JSONL run traces. It answers a narrow question: did the *recorded* commands explicitly required by the user complete successfully in the latest turn, after any recorded file-change events?

## Quick start (Python 3.9+)

Use an explicit JSONL trace from your own project. No account connection or API key is needed by TurnReceipt.

```bash
codex exec --json --sandbox workspace-write "Run npm test and report the result" > run.jsonl
python turnreceipt.py run.jsonl --expect "npm test"
python turnreceipt.py run.jsonl --expect "npm test" --json
```

The Codex command itself uses your normal Codex access/allowance. TurnReceipt only reads the specified file. It does not run commands, read your Codex session directory, call AI, or upload data. On Windows, use a UTF-8 trace (PowerShell 7, or pipe the output to Out-File -Encoding utf8 in Windows PowerShell 5.1; UTF-8 BOM is accepted). If the recorded shell wrapper differs from your expectation, specify the exact command field (do not share raw logs).

Try without Codex using the synthetic fixture:

```bash
python turnreceipt.py examples/passed.jsonl --expect "npm test"
python -m unittest discover -s tests -v
```

The sample is an invented test fixture, not evidence of an actual Codex run.

## Repeatable checks

Keep required commands in a local JSON file:

```json
{"checks": [
  {"name": "Unit tests", "command": "npm test"},
  {"name": "Lint", "command": "npm run lint"}
]}
```

```bash
python turnreceipt.py run.jsonl --config checks.json --markdown
python turnreceipt.py run.jsonl --config checks.json --json
python turnreceipt.py run.jsonl --config checks.json --html > evidence.html
```

Labels are explicit user-supplied text; never put secrets or private names in labels you plan to share. Reports omit raw commands and trace content. The process exits nonzero when any required check is unverified. The included GitHub Actions workflow tests the implementation on Linux, Windows and macOS after publication; those hosted runs have not yet happened.

## Optional installation

```bash
python -m pip install .
turnreceipt --version
turnreceipt examples/passed.jsonl --config examples/checks.json --require-start --ordered
```

The source entry point (`python turnreceipt.py ...`) works without installation.
Installing may need the standard Python build tools. The runtime has no external
dependencies.

## Strict checks

`--require-start` requires a matching observed start before each passing
completion. `--ordered` requires the latest matching completions in the
specified order. Both are opt-in. Missing, failed, stale, out-of-order or
malformed evidence yields a nonzero code.

## Evidence rules

- Each required command is matched exactly (simple POSIX shell wrappers are unwrapped).
- A completed command needs status `completed` and integer exit code 0.
- The latest matching completion wins. After a recorded file change, a successful test must have an observed start after that change; overlapping checks and missing start evidence stay unverified.
- An incomplete or malformed trace cannot pass. Only the latest turn's checks count.
- Exit 0: verified evidence; exit 1: missing, failed, stale or incomplete evidence; exit 2: invalid input.
- JSON, Markdown and HTML output report ordinal checks (or explicitly supplied labels) and event line numbers, not commands, prompts, paths or outputs. Raw input can still contain sensitive content; don't publish it.

## Important limitations

This is **not** a security audit, a CI replacement, proof of source authenticity, or proof that tests are meaningful. Shell commands can modify files without an explicit file_change event; TurnReceipt cannot detect those changes. Commands such as `npm test && npm run lint` must be configured as that complete exact command; do not treat individual components as independently verified. Manually tampered or malicious traces may lie. Run independent CI before shipping.

The release candidate targets the documented `codex exec --json` stdout stream, not undocumented interactive-session logs. Compatibility with real CLI versions and platform-specific command wrappers still needs validation. Local CLI 0.172.0-alpha.2 exposes the JSON option; a live smoke run in the development environment was blocked at CLI initialization. No real trace was produced. The 45 local tests use synthetic fixtures and CLI entry-point calls. The wheel has also been built and installed into a fresh Python virtual environment on Linux. Unknown item types are ignored.

Reference: [OpenAI's official guide to deterministic Codex trace evaluation](https://developers.openai.com/blog/eval-skills).

## Next steps

1. Validate against real Codex CLI traces on Windows, macOS, Linux.
2. Run the prepared CI matrix on GitHub after publication.
3. Add a richer optional visual timeline based only on observed events. The offline HTML evidence table is already available; no fabricated activity.
4. Invite real users to test; record actionable feedback and maintain releases.

Licensed under MIT. This is the first release candidate; source publication and community adoption are separate from local testing. See CONTRIBUTING.md and SECURITY.md.
