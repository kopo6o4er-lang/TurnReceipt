# Real CLI smoke test (not run successfully yet)

This step needs Codex CLI already installed and signed in, in a workspace where Codex can initialize its own runtime. It uses one normal Codex task. TurnReceipt itself requires no AI/API usage.

1. Use a new empty local directory that contains no confidential project files. Put the TurnReceipt release in another directory.
2. Preferred RC2 one-command smoke: after installing TurnReceipt, from the empty directory run the appropriate command. This uses one normal Codex task and defaults to read-only.

   Linux/macOS:
   ```bash
   turnreceipt run --skip-git-repo-check --expect "printf turnreceipt-smoke" --json -- "Run exactly the requested harmless command. Do not read or write files."
   ```

   Windows PowerShell (native Codex executable required):
   ```powershell
   turnreceipt run --skip-git-repo-check --expect "Write-Output turnreceipt-smoke" --json -- "Run exactly the requested harmless command. Do not read or write files."
   ```

   Record OS, Codex and Python versions, wrapper exit code and sanitized report. This does not expose the raw trace. If the shell wrapper differs, the check may be unverified. Diagnose using a separately authorized benign manual smoke below; do not extract normal session logs.

3. Alternative manual evidence smoke (uses a separate Codex task if also running the wrapper above). On a compatible Codex CLI, run:

   Linux/macOS (a Bash-compatible shell):
   ```bash
   codex exec --ephemeral --skip-git-repo-check --sandbox read-only --json      'Run exactly the shell command printf turnreceipt-smoke and report its output. Do not read or write files or use other tools.' > smoke.jsonl
   ```

   Windows PowerShell (choose UTF-8 for the trace):
   ```powershell
   codex exec --ephemeral --skip-git-repo-check --sandbox read-only --json 'Run the exact command Write-Output turnreceipt-smoke and report the output. Do not read or write files or use other tools.' | Out-File -Encoding utf8 smoke.jsonl
   ```

   Check `codex exec --help` first, since flags depend on the version. Do not disable security or use a new account to work around access restrictions.
4. Verify the trace:

   ```bash
   python /path/to/turnreceipt.py smoke.jsonl --expect "printf turnreceipt-smoke" --json
   ```

   On Windows, use the path to turnreceipt.py and the expected PowerShell command. The CLI may record a platform-specific command wrapper; if so, inspect only the smoke trace's command event and configure the exact recorded command.

5. Confirm one positive check succeeds and a nonexistent command fails. Record the CLI version, OS, exit status, and sanitized report. Never publish raw logs.

A failed initialization is not a failed check of the parser. No real CLI trace was generated when tested in the cloud environment because the CLI couldn't initialize on the read-only filesystem.
