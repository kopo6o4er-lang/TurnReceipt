# Contributing to TurnReceipt

Contributions are welcome. This tool deliberately handles only explicit Codex
CLI JSONL input: keep the core offline, dependency-free and deterministic.

- Run `python -m unittest discover -s tests -v` before proposing a change.
- Add a minimal synthetic fixture and regression test for any parser bug.
- Never include actual prompts, company paths, customer data, command output,
  credentials or unredacted trace files in issues or pull requests.
- For CLI compatibility issues, report the version, OS, sanitized event shapes,
  expected status and observed status. Label synthetic examples as such.
- Keep permissions read-only in CI; do not execute commands from a trace.
- Use the MIT license for contributed code. By submitting a contribution you
  indicate that you have the right to release it under that license.

The goal is accurate execution evidence, not predictions about test quality,
agent intent or proof of trace authenticity.
