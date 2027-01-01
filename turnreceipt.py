"""TurnReceipt: local, evidence-based checks of Codex exec JSONL."""
import argparse
import json
import html
import re
import sys
import stat
import os
import platform
import shutil
import subprocess
from pathlib import Path

VERSION = "1.0.0rc2"

MAX_BYTES = 64 * 1024 * 1024
MAX_LINE = 4 * 1024 * 1024


def strict_pairs(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError("Duplicate JSON member.")
        result[key] = value
    return result


def reject_constant(value):
    raise ValueError("Non-standard JSON constant.")


def strict_loads(text):
    value = json.loads(text, object_pairs_hook=strict_pairs, parse_constant=reject_constant)
    # Check structural depth without recursive Python traversal.
    stack = [(value, 0)]
    while stack:
        node, depth = stack.pop()
        if depth > 64:
            raise ValueError("JSON nesting exceeds the supported limit.")
        if isinstance(node, dict):
            stack.extend((child, depth + 1) for child in node.values())
        elif isinstance(node, list):
            stack.extend((child, depth + 1) for child in node)
    return value


def require_regular_file(path, limit):
    info = path.stat()
    if not stat.S_ISREG(info.st_mode) or info.st_size > limit:
        raise ValueError("Input must be a regular file within the size limit.")



def normalize(command):
    """Match only exact commands, optionally unwrapping a simple POSIX shell."""
    if not isinstance(command, str):
        return ""
    command = command.strip()
    # Do not split or execute shell syntax. Use exact equality after unwrapping.
    import shlex
    try:
        parts = shlex.split(command)
    except ValueError:
        return command
    if len(parts) == 3 and re.fullmatch(r"(?:/[^\s]+/)?(?:bash|sh|zsh)", parts[0]) and parts[1] in ("-c", "-lc"):
        return parts[2].strip()
    return command


def inspect(lines, expected, require_start=False, ordered=False):
    targets = [normalize(x) for x in expected]
    found = [None] * len(targets)
    active = {}
    seen_completed = set()
    last_change = 0
    problems = 0
    records = 0
    completed = False
    turn_open = False
    turns = 0
    for line_no, raw in enumerate(lines, 1):
        if not raw.strip():
            continue
        if len(raw) > MAX_LINE:
            problems += 1
            continue
        try:
            event = strict_loads(raw)
        except (ValueError, UnicodeError, RecursionError):
            problems += 1
            continue
        if not isinstance(event, dict) or not isinstance(event.get("type"), str):
            problems += 1
            continue
        records += 1
        kind = event["type"]
        if kind == "turn.started":
            if turn_open:
                problems += 1
            turns += 1
            turn_open = True
            completed = False
            active.clear()
            seen_completed.clear()
            found = [None] * len(targets)
            last_change = 0
        elif kind in ("turn.completed", "turn.failed"):
            if not turn_open:
                problems += 1
            completed = kind == "turn.completed" and not active
            if active:
                problems += 1
            turn_open = False
        elif kind == "error":
            problems += 1
        elif kind in ("item.started", "item.updated", "item.completed"):
            item = event.get("item")
            if not turn_open or not isinstance(item, dict):
                problems += 1
                continue
            item_type = item.get("type")
            ident = item.get("id")
            if not isinstance(ident, str):
                problems += 1
                continue
            if item_type not in ("command_execution", "file_change"):
                continue
            if kind == "item.started":
                if ident in active or ident in seen_completed:
                    problems += 1
                active[ident] = (item_type, normalize(item.get("command")), line_no)
            elif kind == "item.completed":
                if ident in seen_completed:
                    problems += 1
                seen_completed.add(ident)
                earlier = active.pop(ident, None)
                if item_type == "file_change":
                    # Conservative: even a failed change can leave modifications.
                    last_change = line_no
                else:
                    cmd = normalize(item.get("command"))
                    if earlier and earlier[:2] != (item_type, cmd):
                        problems += 1
                    # Completion is the evidence; an exact exit code is needed.
                    for i, expected_cmd in enumerate(targets):
                        if cmd == expected_cmd:
                            code = item.get("exit_code")
                            passed = type(code) is int and code == 0 and item.get("status") == "completed"
                            found[i] = (line_no, passed, earlier[2] if earlier else None)
    checks = []
    for index, entry in enumerate(found, 1):
        if entry is None:
            status = "missing"
        elif not entry[1]:
            status = "failed"
        elif require_start and entry[2] is None:
            status = "missing_start"
        elif last_change and (entry[2] is None or entry[2] < last_change):
            status = "stale_after_file_change"
        else:
            status = "passed"
        checks.append({"check": index, "status": status, "event_line": entry[0] if entry else None})
    order_ok = True
    if ordered:
        observed_lines = [row["event_line"] for row in checks]
        order_ok = all(line is not None for line in observed_lines) and all(
            first < second for first, second in zip(observed_lines, observed_lines[1:])
        )
    valid = bool(targets) and all(targets) and turns > 0 and completed and not turn_open and not active and not problems
    return {
        "schema": "turnreceipt-v1",
        "result": "pass" if valid and order_ok and all(x["status"] == "passed" for x in checks) else "not_verified",
        "trace_complete": valid,
        "parsed_records": records,
        "parse_or_sequence_errors": problems,
        "last_file_change_event_line": last_change or None,
        "checks": checks,
        "require_start": require_start,
        "ordered": ordered,
        "order_satisfied": order_ok if ordered else None,
        "scope": "Latest turn; exact command completion and recorded file_change events only",
    }


def load_config(path):
    """Allow only named, exact checks; names must be safe report labels."""
    require_regular_file(path, 65536)
    with path.open("r", encoding="utf-8-sig") as stream:
        config = strict_loads(stream.read(65537))
    if not isinstance(config, dict) or set(config) != {"checks"}:
        raise ValueError('Config must contain only "checks".')
    checks = config["checks"]
    if not isinstance(checks, list) or not 1 <= len(checks) <= 100:
        raise ValueError("Configure 1–100 checks.")
    labels, commands = [], []
    for entry in checks:
        if not isinstance(entry, dict) or set(entry) != {"name", "command"}:
            raise ValueError("Each check must have name and command.")
        label, command = entry["name"], entry["command"]
        if not isinstance(label, str) or not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9 _.-]{0,63}", label):
            raise ValueError("Check names must be simple ASCII labels, 1–64 characters.")
        if label in labels or not isinstance(command, str) or not normalize(command):
            raise ValueError("Duplicate check label or empty command.")
        labels.append(label)
        commands.append(command)
    return labels, commands


def markdown_report(report):
    lines = [
        "# TurnReceipt evidence report",
        "",
        f"**Result:** {report['result'].upper()}",
        f"**Complete trace:** {report['trace_complete']}",
        f"**Ordered checks:** {report['order_satisfied'] if report['ordered'] else 'not required'}",
        "",
        "| Check | Status | Event line |",
        "|---|---|---:|",
    ]
    for row in report["checks"]:
        label = row.get("name", str(row["check"]))
        lines.append(f"| {label} | {row['status']} | {row['event_line'] or '—'} |")
    if "capture_status" in report:
        lines += ["", f"Codex process: {report['capture_status']}; exit code: {report['codex_exit_code']}"]
    lines += ["", "Verifies recorded evidence only, not code quality or trace authenticity."]
    return "\n".join(lines)


def html_report(report):
    """Offline, escaped report. No external resources or raw trace content."""
    esc = html.escape
    result = report["result"]
    verified = result == "pass"
    label = "Evidence verified" if verified else "Evidence not verified"
    total = len(report["checks"])
    passed = sum(row["status"] == "passed" for row in report["checks"])
    rows = []
    for row in report["checks"]:
        name = esc(str(row.get("name", f"Check {row['check']}")))
        state = esc(row["status"].replace("_", " "))
        line = esc(str(row["event_line"] or "—"))
        style = "ok" if row["status"] == "passed" else "warn"
        rows.append(f'<tr><td>{name}</td><td><span class="badge {style}">{state}</span></td><td>{line}</td></tr>')
    complete = "Complete" if report["trace_complete"] else "Incomplete / invalid"
    last = report["last_file_change_event_line"] or "None recorded"
    process_status = ""
    if "capture_status" in report:
        process_status = f'<p>Codex process: {esc(str(report["capture_status"]))}; exit code: {esc(str(report["codex_exit_code"]))}</p>' 
    return f"""<!doctype html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>TurnReceipt | Evidence report</title><style>
*{{box-sizing:border-box}}body{{margin:0;background:#f5f5f0;color:#17251f;font:16px/1.55 system-ui,sans-serif}}
main{{max-width:900px;margin:auto;padding:clamp(22px,5vw,62px)}}header{{display:flex;align-items:center;justify-content:space-between;gap:12px;border-bottom:1px solid #cdd3c9;padding-bottom:14px;letter-spacing:.03em;font-size:13px;font-weight:700}}
h1{{font-size:clamp(34px,6vw,62px);line-height:1.06;letter-spacing:-.055em;margin:34px 0 14px}}.eyebrow{{text-transform:uppercase;letter-spacing:.14em;font-size:11px;font-weight:bold;color:#4d675c}}.summary{{background:#fff;border:1px solid #d2d8d0;padding:20px;margin:25px 0;border-left:5px solid #{"337c59" if verified else "b56b1d"}}}
.metrics{{display:grid;grid-template-columns:repeat(auto-fit,minmax(150px,1fr));gap:10px;margin:24px 0}}.metric{{background:white;border:1px solid #d2d8d0;padding:14px}}.metric small{{display:block;color:#4d675c;font-size:12px}}.metric strong{{font-size:20px}}
h2{{font-size:22px;letter-spacing:-.025em}}.table-wrap{{overflow-x:auto;background:white;border:1px solid #d2d8d0}}table{{border-collapse:collapse;width:100%;text-align:left;font-size:14px}}td,th{{padding:14px 12px;border-bottom:1px solid #e3e7e0}}th{{font-size:12px;color:#4d675c}}.badge{{display:inline-block;padding:3px 8px;border-radius:6px;white-space:nowrap;font-size:12px;font-weight:700}}.ok{{color:#23563a;background:#deeee2}}.warn{{color:#794510;background:#fae9cd}}
footer{{font-size:13px;color:#3f534b;border-top:1px solid #cdd3c9;padding-top:18px;margin-top:30px}}@media(max-width:400px){{td,th{{padding:10px 6px}}.badge{{white-space:normal}}}}
</style></head><body><main><header><span>TURNRECEIPT / {VERSION}</span><span>LOCAL · OFFLINE</span></header>
<p class="eyebrow" style="margin-top:28px">Execution evidence / latest turn</p><h1>{label}</h1>
<div class="summary">{passed} of {total} required checks have passing evidence. Trace state: <strong>{complete}</strong>. Ordered checks: {report["order_satisfied"] if report["ordered"] else "not required"}.</div>
<div class="metrics"><div class="metric"><small>Parsed records</small><strong>{report["parsed_records"]}</strong></div><div class="metric"><small>Sequence / parse errors</small><strong>{report["parse_or_sequence_errors"]}</strong></div><div class="metric"><small>Last recorded file change (line)</small><strong>{last}</strong></div></div>
{process_status}<h2>Required checks</h2><div class="table-wrap"><table><thead><tr><th>Name</th><th>Evidence status</th><th>Trace line</th></tr></thead><tbody>{"".join(rows)}</tbody></table></div>
<footer>Recorded evidence only. Not proof of code quality, trace authenticity, or unrecorded filesystem changes. No prompts, command text, outputs, or file paths are embedded. Explicit labels may still contain user-supplied details.</footer></main></body></html>"""


def add_check_arguments(parser):
    source = parser.add_mutually_exclusive_group(required=True)
    source.add_argument("--expect", action="append", help="Exact test command; repeat as needed")
    source.add_argument("--config", type=Path, help="JSON file of named exact checks")
    output = parser.add_mutually_exclusive_group()
    output.add_argument("--json", action="store_true", help="Privacy-minimized JSON report")
    output.add_argument("--markdown", action="store_true", help="Privacy-minimized Markdown report")
    output.add_argument("--html", action="store_true", help="Standalone offline HTML report")
    parser.add_argument("--require-start", action="store_true", help="Require matching start and completion for each passing check")
    parser.add_argument("--ordered", action="store_true", help="Require latest successful completions in the configured order")


def get_checks(parser, args):
    labels = []
    if args.config:
        try:
            labels, commands = load_config(args.config)
        except (OSError, ValueError, UnicodeError, RecursionError):
            parser.error("Invalid named-check configuration.")
    else:
        commands = args.expect
    if any(not normalize(c) for c in commands):
        parser.error("Expected commands cannot be empty.")
    return labels, commands


def render_report(args, labels, report):
    for row, label in zip(report["checks"], labels):
        row["name"] = label
    if args.json:
        print(json.dumps(report, indent=2))
    elif args.markdown:
        print(markdown_report(report))
    elif args.html:
        print(html_report(report))
    else:
        print(f"TurnReceipt: {report['result'].upper()}")
        print(f"Complete trace: {report['trace_complete']}; records: {report['parsed_records']}")
        if "capture_status" in report:
            print(f"Codex process: {report['capture_status']}; exit code: {report['codex_exit_code']}")
        if report["ordered"]:
            print(f"Order satisfied: {report['order_satisfied']}")
        for row in report["checks"]:
            label = row.get("name", row["check"])
            print(f"Check {label}: {row['status']} (event line {row['event_line'] or 'none'})")
        print("This verifies trace evidence, not code quality or trace authenticity.")


def resolve_windows_npm(shim, machine):
    """Resolve common npm layout to a native executable; never invoke the shim."""
    arch, triple = {
        "amd64": ("x64", "x86_64-pc-windows-msvc"),
        "x86_64": ("x64", "x86_64-pc-windows-msvc"),
        "arm64": ("arm64", "aarch64-pc-windows-msvc"),
        "aarch64": ("arm64", "aarch64-pc-windows-msvc"),
    }.get(machine.lower(), (None, None))
    if not shim or not arch:
        return None
    package = Path(shim).parent / "node_modules" / "@openai" / "codex"
    platform_package = "codex-win32-" + arch
    roots = (
        package / "node_modules" / "@openai" / platform_package,
        package.parent / platform_package,
        package,
    )
    for root in roots:
        candidate = root / "vendor" / triple / "bin" / "codex.exe"
        if candidate.is_file():
            return str(candidate.resolve())
    return None


def resolve_codex(executable=None):
    """Find a native executable without invoking a shell or Windows batch shim."""
    if executable is None:
        if os.name == "nt":
            path = shutil.which("codex.exe") or resolve_windows_npm(shutil.which("codex.cmd"), platform.machine())
        else:
            path = shutil.which("codex")
    else:
        # Explicit binary path, not shell words or a search term.
        value = Path(executable).expanduser()
        path = str(value.resolve()) if value.is_file() else None
    if not path or not Path(path).is_file():
        raise ValueError("Native Codex executable not found.")
    if os.name == "nt" and Path(path).suffix.lower() != ".exe":
        raise ValueError("Windows requires a native Codex .exe (not .cmd/.bat).")
    return path


def build_codex_argv(binary, prompt, commands, workspace_write=False, skip_git_repo=False, request_checks=True):
    task = prompt
    if request_checks:
        task += ("\n\nTurnReceipt verification request: after the final changes, run the "
                 "following explicitly configured commands exactly when safe and authorized. "
                 "Report failures, skipped checks, or authorization blockers honestly. "
                 "Do not change permissions, fabricate evidence, or bypass restrictions.\n")
        task += "\n".join("- " + command for command in commands)
    argv = [binary, "exec", "--json", "--ephemeral", "--sandbox",
            "workspace-write" if workspace_write else "read-only"]
    if skip_git_repo:
        argv.append("--skip-git-repo-check")
    return argv + ["--", task]


def bounded_lines(stream):
    """Read byte-bounded JSONL, not unbounded lines or raw trace files."""
    total = 0
    first = True
    while True:
        line = stream.readline(MAX_LINE + 1)
        if not line:
            return
        total += len(line)
        if len(line) > MAX_LINE or total > MAX_BYTES:
            raise ValueError("Captured trace exceeded supported size.")
        yield line.decode("utf-8-sig" if first else "utf-8")
        first = False


def finish_child(process):
    """Terminate the direct subprocess after failure or interruption."""
    if process.poll() is not None:
        return
    try:
        process.terminate()
    except ProcessLookupError:
        return
    try:
        process.wait(timeout=3)
    except subprocess.TimeoutExpired:
        process.kill()
        process.wait()


def capture_run(argv, commands, require_start=False, ordered=False):
    """Run a deliberately selected Codex CLI once. Return report and wrapper exit code.

    0: Codex and all expected evidence passed.
    1: Codex completed, but evidence is not verified.
    2: un-decodable/oversize captured stream.
    3: Codex failed to start or exited nonzero.
    130: interrupted by user.
    """
    def empty_report():
        return inspect([], commands, require_start=require_start, ordered=ordered)

    report = None
    process = None
    status = "completed"
    exit_code = None
    wrapper_code = 3
    try:
        # No shell; no raw trace stored or echoed; no access to session files.
        # A caller's prompt is one argument after a literal option delimiter.
        process = subprocess.Popen(argv, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE,
                                   stderr=subprocess.DEVNULL, shell=False)
        report = inspect(bounded_lines(process.stdout), commands,
                         require_start=require_start, ordered=ordered)
        exit_code = process.wait()
        if exit_code != 0:
            status = "child_failed"
            wrapper_code = 3
            report["result"] = "not_verified"
        else:
            wrapper_code = 0 if report["result"] == "pass" else 1
    except (ValueError, UnicodeError):
        status = "invalid_stream"
        wrapper_code = 2
    except OSError:
        status = "launch_failed" if process is None else "capture_failed"
        wrapper_code = 3
    except KeyboardInterrupt:
        status = "interrupted"
        wrapper_code = 130
    finally:
        if process is not None:
            try:
                finish_child(process)
            finally:
                if process.stdout is not None:
                    process.stdout.close()
                if exit_code is None:
                    exit_code = process.poll()
    if report is None:
        report = empty_report()
    if wrapper_code != 0:
        report["result"] = "not_verified"
    report["capture_status"] = status
    report["codex_exit_code"] = exit_code
    return report, wrapper_code


def run_main(argv):
    parser = argparse.ArgumentParser(prog="turnreceipt run", allow_abbrev=False,
        description="Launch one explicit Codex exec task and automatically verify its live JSONL evidence.")
    add_check_arguments(parser)
    parser.add_argument("--workspace-write", action="store_true",
                        help="Explicitly let Codex edit the current workspace; default read-only")
    parser.add_argument("--skip-git-repo-check", action="store_true", help="Allow a non-git scratch directory")
    parser.add_argument("--codex", help="Absolute or relative path to an already installed native Codex executable")
    parser.add_argument("--no-request-checks", action="store_true", help="Verify only; do not append a request to run checks")
    parser.add_argument("prompt", help="One explicit task prompt, after --")
    args = parser.parse_args(argv)
    labels, commands = get_checks(parser, args)
    if not args.prompt.strip() or args.prompt == "-":
        parser.error("Provide a nonempty task prompt; stdin prompts are not supported.")
    try:
        binary = resolve_codex(args.codex)
    except (ValueError, OSError):
        print("Codex executable not found. Install Codex separately; on Windows provide its native .exe path with --codex.", file=sys.stderr)
        return 3
    cmd = build_codex_argv(binary, args.prompt, commands, args.workspace_write,
                           args.skip_git_repo_check, not args.no_request_checks)
    print("Running one Codex task; raw output hidden. Press Ctrl+C to interrupt.", file=sys.stderr)
    report, code = capture_run(cmd, commands, args.require_start, args.ordered)
    render_report(args, labels, report)
    return code


def main(argv=None):
    argv = list(sys.argv[1:] if argv is None else argv)
    # Preserve the original trace CLI. The reserved literal 'run' is the new
    # command; use ./run if a local trace file is actually named run.
    if argv and argv[0] == "run":
        return run_main(argv[1:])
    parser = argparse.ArgumentParser(description=__doc__ + " Use 'turnreceipt run --help' for automatic mode.")
    parser.add_argument("--version", action="version", version=VERSION)
    parser.add_argument("trace", type=Path, help="Explicit codex exec --json file")
    add_check_arguments(parser)
    args = parser.parse_args(argv)
    labels, commands = get_checks(parser, args)
    try:
        require_regular_file(args.trace, MAX_BYTES)
        with args.trace.open("r", encoding="utf-8-sig") as stream:
            report = inspect(stream, commands, require_start=args.require_start, ordered=args.ordered)
    except (OSError, ValueError, UnicodeError):
        print("Unable to read a valid UTF-8 trace within the size limit.", file=sys.stderr)
        return 2
    render_report(args, labels, report)
    return 0 if report["result"] == "pass" else 1


if __name__ == "__main__":
    raise SystemExit(main())
