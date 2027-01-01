# TurnReceipt · 1.0.0rc1

**Check the evidence behind a Codex testing claim, locally.**

A successful test can become stale after a recorded code change. TurnReceipt checks an explicit `codex exec --json` trace for successful recorded completions of the exact commands you required in the latest turn, after recorded file changes.

No runtime dependencies, API keys, AI calls or uploads. Python 3.9+ · MIT · release candidate.

## Try it in 60 seconds (no Codex needed)

```bash
git clone https://github.com/kopo6o4er-lang/TurnReceipt.git
cd TurnReceipt
python turnreceipt.py examples/passed.jsonl --expect "npm test"
python turnreceipt.py examples/stale.jsonl --expect "npm test"
```

These are synthetic fixtures, not real Codex sessions. The first prints `TurnReceipt: PASS` (exit 0); the second prints `TurnReceipt: NOT_VERIFIED` with `stale_after_file_change` (exit 1).

## Check your own Codex run

In a project you are authorized to test, capture an explicit JSONL trace from an actual Codex CLI invocation (substitute your test command):

```bash
codex exec --json --sandbox workspace-write "Run npm test and report the result" > run.jsonl
python /path/to/TurnReceipt/turnreceipt.py run.jsonl --expect "npm test"
```

The Codex command uses your normal Codex access/allowance. TurnReceipt only reads the explicit file; it does not execute commands, open your Codex session directory, call AI or upload data. On Windows use PowerShell 7 or pipe to `Out-File -Encoding utf8` in Windows PowerShell 5.1 (UTF-8 BOM accepted). If the recorded shell wrapper differs from your expectation, specify the exact command field locally. Do not share raw logs.

## Repeatable checks and reports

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

Run from the TurnReceipt directory or use the full script path, with the actual trace and config paths. Labels are explicit user-supplied text; never put secrets or private names in labels you plan to share. Reports omit raw commands and trace content. The process exits nonzero when required evidence is unverified.

## Optional installation

```bash
python -m pip install .
turnreceipt --version
turnreceipt examples/passed.jsonl --config examples/checks.json --require-start --ordered
python -m unittest discover -s tests -v
```

The source entry point works without installation. Installing may require standard Python build tools; the runtime has no external dependencies.

## Strict checks

`--require-start` requires a matching observed start before each passing completion. `--ordered` requires the latest matching completions in the specified order. Both are opt-in. Missing, failed, stale, out-of-order or malformed evidence yields a nonzero code.

## Evidence rules

- Each required command is matched exactly (simple POSIX shell wrappers are unwrapped).
- A completed command needs status `completed` and integer exit code 0.
- The latest matching completion wins. After a recorded file change, a successful test must have an observed start after that change; overlapping checks and missing start evidence stay unverified.
- An incomplete or malformed trace cannot pass. Only the latest turn's checks count.
- Exit 0: verified evidence; exit 1: missing, failed, stale or incomplete evidence; exit 2: invalid input.
- JSON, Markdown and HTML reports use ordinal checks (or explicit labels) and event line numbers, not commands, prompts, paths or outputs. Raw input can contain sensitive content; do not publish it.

## Verification status

[GitHub Actions run](https://github.com/kopo6o4er-lang/TurnReceipt/actions/runs/53025863702) · 45 local automated tests (synthetic fixtures plus CLI entry points).

| Platform | Python 3.9 | Python 3.12 |
|---|---|---|
| Ubuntu 24.04 | Passed | Passed |
| Windows | Passed | Passed |
| macOS 15 | Not verified | Not verified |

The macOS jobs were cancelled before executing their steps; we do not claim macOS compatibility. The wheel was also built and installed into a fresh Python virtual environment on Linux. These checks verify the tool against fixtures, not a live Codex trace.

## Important limitations

This is **not** a security audit, a CI replacement, proof of source authenticity, or proof that tests are meaningful. Shell commands can modify files without an explicit file_change event; TurnReceipt cannot detect those changes. Commands such as `npm test && npm run lint` must be configured as that complete exact command; do not treat individual components as independently verified. Tampered traces may lie. Run independent CI before shipping.

The release candidate targets the documented `codex exec --json` stdout stream, not undocumented interactive-session logs. A development-environment live smoke run was blocked at CLI initialization; no actual trace was produced. Real CLI version and platform wrapper compatibility still needs validation. Unknown item types are ignored.

Reference: [OpenAI's official guide to deterministic Codex trace evaluation](https://developers.openai.com/blog/eval-skills).

## Help test the release candidate

We welcome real Codex CLI users. Try the [smoke test](SMOKE-TEST.md) on a disposable project or harmless command and [report your result](https://github.com/kopo6o4er-lang/TurnReceipt/issues). Include only your operating system, Python/Codex versions, expected vs. observed result, and a minimal synthetic reproduction if you encounter a bug. Do not attach raw logs, private code or credentials.

Next milestones: actual Codex trace compatibility, macOS coverage, fixes based on independent feedback, and a stable release.

Licensed under MIT. See [CONTRIBUTING.md](CONTRIBUTING.md) and [SECURITY.md](SECURITY.md).
