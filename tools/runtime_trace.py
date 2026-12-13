Failed to create stream fd: Operation not permitted
Failed to create stream fd: Operation not permitted
Failed to create stream fd: Operation not permitted
#!/usr/bin/env python3
"""Synthetic-only, fail-closed runtime observation harness for DC-001.

This harness combines a pytest protocol wrapper and Python audit events with a
Linux ``strace -f`` process-tree capture. It deliberately never proves trace
completeness or prediction eligibility. Its controls demonstrate observations
and known blind spots; they are not candidate-study instrumentation approval.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile
import threading
import time
from typing import Any, Sequence

try:  # Pytest is optional for using the non-plugin helpers.
    import pytest
except ImportError:  # pragma: no cover - used only when pytest is absent.
    pytest = None


SCHEMA = "CIR-01-DC-001/runtime-trace-synthetic-v2"
SYNTHETIC_MARKER = ".cir01-synthetic-fixture"
SYNTHETIC_MARKER_CONTENT = "CIR-01-SYNTHETIC-FIXTURE-V1\n"
DEFAULT_MAX_TRACE_BYTES = 8 * 1024 * 1024
DEFAULT_MAX_EVENTS = 20_000

# These are known blind spots, not claims that the current machine exercised
# every one of them. They are always present in every report.
PERMANENT_GAPS = (
    "trace_is_synthetic_only_and_never_prediction_eligible",
    "strace_cannot_prove_vdso_clock_reads_or_all_clock_semantics",
    "mmap_records_mapping_requests_not_page_fault_bytes_or_consumed_contents",
    "preopened_fd_reads_are_not_reliably_bound_to_the_file_or_test",
    "python_audit_events_are_selected_events_not_a_complete_syscall_trace",
    "python_audit_open_events_do_not_bind_exact_bytes_consumed",
    "exec_descendants_are_seen_by_strace_but_not_proven_test_attributed",
    "detached_or_untraced_subprocesses_cannot_be_excluded_by_this_harness",
    "trace_size_or_missing_terminator_detects_some_truncation_not_all_loss",
    "trace_integrity_does_not_authenticate_the_tracer_or_evidence_origin",
)

SYSCALL_RE = re.compile(
    r"\b(open|openat|openat2|creat|read|pread64|readv|preadv|mmap|mmap2|"
    r"execve|execveat|clone|clone3|fork|vfork|clock_gettime|clock_gettime64|"
    r"gettimeofday|time|clock_nanosleep|nanosleep|getrandom|socket|connect|"
    r"sendto|recvfrom|sendmsg|recvmsg)\s*\("
)
PID_RE = re.compile(r"^\s*(?:\[pid\s+(\d+)\]\s+|(\d+)\s+)")
TEST_ID_RE = re.compile(r"^[^\x00\r\n]{1,512}$")


def sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def _json_bytes(value: Any) -> bytes:
    return (json.dumps(value, sort_keys=True, ensure_ascii=False,
                       separators=(",", ":")) + "\n").encode("utf-8")


def _write_json(path: Path, value: Any) -> None:
    path.write_bytes(_json_bytes(value))


def _safe_path(value: Any) -> str | None:
    if isinstance(value, bytes):
        try:
            value = os.fsdecode(value)
        except (UnicodeError, ValueError):
            return None
    if isinstance(value, (str, os.PathLike)):
        try:
            return os.path.abspath(os.fspath(value))
        except (TypeError, ValueError, OSError):
            return None
    return None


def parse_os_trace(data: bytes, *, max_bytes: int = DEFAULT_MAX_TRACE_BYTES,
                   process_exit: int | None = 0) -> dict[str, Any]:
    """Return bounded syscall summaries and conservative coverage diagnostics."""
    oversized = len(data) > max_bytes
    bounded = data[:max_bytes]
    terminated = bool(bounded) and bounded.endswith(b"\n") and not oversized
    text = bounded.decode("utf-8", errors="replace")
    counts: dict[str, int] = {}
    pids: set[str] = set()
    terminal_pids: set[str] = set()
    process_calls = 0
    for line in text.splitlines():
        pid_match = PID_RE.match(line)
        pid = (pid_match.group(1) or pid_match.group(2)) if pid_match else None
        if pid:
            pids.add(pid)
            if "+++ exited with" in line or "+++ killed by" in line:
                terminal_pids.add(pid)
        match = SYSCALL_RE.search(line)
        if match:
            name = match.group(1)
            counts[name] = counts.get(name, 0) + 1
            if name in {"clone", "clone3", "fork", "vfork", "execve", "execveat"}:
                process_calls += 1
    nonzero = process_exit not in (None, 0)
    reasons = []
    if not bounded:
        reasons.append("empty_os_trace")
    if oversized:
        reasons.append("trace_exceeds_configured_byte_limit")
    if bounded and not terminated:
        reasons.append("trace_missing_final_newline_or_was_truncated")
    if process_exit is None:
        reasons.append("tracer_exit_status_unavailable")
    elif nonzero:
        reasons.append("tracer_or_tracee_exit_nonzero")
    if pids and terminal_pids != pids:
        reasons.append("not_every_observed_pid_has_a_terminal_record")
    if not pids:
        reasons.append("process_ids_not_proven_from_trace_format")
    return {
        "sha256": sha256(data),
        "bytes": len(data),
        "bounded_bytes_examined": len(bounded),
        "truncated_or_over_limit": oversized or (bool(bounded) and not terminated),
        "final_newline_present": terminated,
        "process_exit": process_exit,
        "observed_pid_count": len(pids),
        "terminal_pid_count": len(terminal_pids),
        "process_tree_syscall_count": process_calls,
        "syscall_counts": dict(sorted(counts.items())),
        "observed_categories": {
            "file_open": any(k in counts for k in ("open", "openat", "openat2", "creat")),
            "file_read": any(k in counts for k in ("read", "pread64", "readv", "preadv")),
            "mmap_request": any(k in counts for k in ("mmap", "mmap2")),
            "process_creation_or_exec": process_calls > 0,
            "clock_syscall": any(k in counts for k in ("clock_gettime", "clock_gettime64", "gettimeofday", "time", "clock_nanosleep", "nanosleep")),
            "entropy_syscall": "getrandom" in counts,
            "network_syscall": any(k in counts for k in ("socket", "connect", "sendto", "recvfrom", "sendmsg", "recvmsg")),
        },
        "coverage_diagnostics": reasons,
        "completeness": "UNVERIFIABLE",
    }


class RuntimeTracer:
    """Selected Python audit events with pytest-protocol-scoped test markers."""

    def __init__(self, *, max_events: int = DEFAULT_MAX_EVENTS) -> None:
        self.max_events = max_events
        self._active = False
        self._lock = threading.RLock()
        self._events: list[dict[str, Any]] = []
        self._tests: dict[str, dict[str, Any]] = {}
        self._current_test: str | None = None
        self._sequence = 0
        self._hook_installed = False
        self._observer_error = False
        self._event_limit_hit = False

    def start(self) -> None:
        with self._lock:
            if self._active:
                raise RuntimeError("tracer already active")
            self._events = []
            self._tests = {}
            self._current_test = None
            self._sequence = 0
            self._observer_error = False
            self._event_limit_hit = False
            if not self._hook_installed:
                # Audit hooks cannot be removed; old tracers remain inert.
                sys.addaudithook(self._audit)
                self._hook_installed = True
            self._active = True

    def stop(self) -> dict[str, Any]:
        with self._lock:
            if not self._active:
                raise RuntimeError("tracer is not active")
            if self._current_test is not None:
                self._tests[self._current_test]["ended"] = False
                self._tests[self._current_test]["outcome"] = "INCOMPLETE"
                self._current_test = None
                self._observer_error = True
            self._active = False
            return self.report()

    def begin_test(self, node_id: str) -> None:
        with self._lock:
            self._require_active()
            if not isinstance(node_id, str) or not TEST_ID_RE.fullmatch(node_id) or node_id in self._tests:
                raise ValueError("test node ID must be nonempty, safe, and unique")
            if self._current_test is not None:
                raise RuntimeError("nested test interval")
            self._tests[node_id] = {
                "started": True, "ended": False, "outcome": "PENDING",
                "start_pid": os.getpid(), "started_wall_ns": time.time_ns(),
                "end_pid": None, "ended_wall_ns": None,
            }
            self._current_test = node_id

    def end_test(self, outcome: str = "COMPLETED") -> None:
        with self._lock:
            self._require_active()
            if self._current_test is None:
                raise RuntimeError("no active test interval")
            if outcome not in {"PASSED", "FAILED", "SKIPPED", "XFAILED", "XPASSED", "COMPLETED"}:
                raise ValueError("unsupported test outcome")
            record = self._tests[self._current_test]
            record.update(ended=True, outcome=outcome, end_pid=os.getpid(),
                          ended_wall_ns=time.time_ns())
            self._current_test = None

    def report(self) -> dict[str, Any]:
        with self._lock:
            body: dict[str, Any] = {
                "schema": SCHEMA,
                "observation_scope": "selected_python_audit_events_plus_external_strace_process_tree",
                "trace_completeness": "UNVERIFIABLE",
                "prediction_eligible": False,
                "tests": {key: dict(value) for key, value in sorted(self._tests.items())},
                "python_audit_events": [dict(event) for event in self._events],
                "event_count": len(self._events),
                "event_limit": self.max_events,
                "event_stream_truncated": self._event_limit_hit,
                "coverage_gaps": list(PERMANENT_GAPS),
                "observer_error": self._observer_error,
            }
            body["python_audit_sha256"] = sha256(_json_bytes(body))
            return body

    def _require_active(self) -> None:
        if not self._active:
            raise RuntimeError("tracer is not active")

    def _append(self, event: str, kind: str, details: dict[str, Any]) -> None:
        if len(self._events) >= self.max_events:
            self._event_limit_hit = True
            return
        self._sequence += 1
        self._events.append({"sequence": self._sequence, "wall_ns": time.time_ns(),
                             "pid": os.getpid(), "test_id": self._current_test,
                             "event": event, "kind": kind,
                             "classification": "OBSERVED_EVENT_ONLY", **details})

    def _audit(self, event: str, args: tuple[Any, ...]) -> None:
        if not self._active:
            return
        try:
            with self._lock:
                if event == "open":
                    path = _safe_path(args[0]) if args else None
                    mode = args[1] if len(args) > 1 and isinstance(args[1], str) else None
                    flags = args[2] if len(args) > 2 and isinstance(args[2], int) else None
                    self._append(event, "file_open_attempt", {
                        "path": path, "mode": mode, "flags": flags,
                        "content_sha256": None,
                    })
                elif event == "subprocess.Popen":
                    executable = _safe_path(args[0]) if args else None
                    argv = args[1] if len(args) > 1 else None
                    self._append(event, "process_start_attempt", {
                        "executable_basename": Path(executable).name if executable else None,
                        "argument_count": len(argv) if isinstance(argv, (tuple, list)) else None,
                    })
                elif event in {"os.system", "os.exec", "os.posix_spawn", "os.fork"}:
                    self._append(event, "process_operation", {})
                elif event.startswith("socket."):
                    self._append(event, "network_operation", {"operation": event})
                # Deliberately do not infer clock/entropy/file-read coverage
                # from missing audit events.
        except BaseException:
            # Never change application behavior; loss is explicit and fail-closed.
            self._observer_error = True


_PYTEST_TRACER: RuntimeTracer | None = None
_PYTEST_PHASES: dict[str, list[str]] = {}


def pytest_sessionstart(session: Any) -> None:
    """pytest plugin hook: install the audit hook before collection begins."""
    global _PYTEST_TRACER, _PYTEST_PHASES
    output = os.environ.get("CIR01_AUDIT_OUT")
    if not output:
        raise RuntimeError("CIR01_AUDIT_OUT is required for synthetic tracing")
    if os.environ.get("PYTEST_XDIST_WORKER") or "xdist" in os.environ.get("PYTEST_ADDOPTS", ""):
        raise RuntimeError("parallel pytest execution is unsupported")
    _PYTEST_PHASES = {}
    _PYTEST_TRACER = RuntimeTracer()
    _PYTEST_TRACER.start()


def pytest_configure(config: Any) -> None:
    """Reject configured xdist even when it came from pytest configuration."""
    option = getattr(config, "option", None)
    if option is not None and (getattr(option, "numprocesses", None)
                               or getattr(option, "dist", "no") not in (None, "no")):
        raise RuntimeError("parallel pytest execution is unsupported")


if pytest is not None:
    @pytest.hookimpl(hookwrapper=True, tryfirst=True)
    def pytest_runtest_protocol(item: Any, nextitem: Any):
        """Bracket the whole protocol, including fixture setup and teardown."""
        if _PYTEST_TRACER is None:
            raise RuntimeError("runtime tracer did not start before test protocol")
        node_id = str(item.nodeid)
        _PYTEST_TRACER.begin_test(node_id)
        _PYTEST_PHASES[node_id] = []
        outcome = yield
        try:
            outcome.get_result()
        except BaseException:
            _PYTEST_TRACER.end_test("FAILED")
            raise
        phases = _PYTEST_PHASES.pop(node_id, [])
        if "failed" in phases:
            status = "FAILED"
        elif "skipped" in phases:
            status = "SKIPPED"
        elif "xfailed" in phases:
            status = "XFAILED"
        elif "xpassed" in phases:
            status = "XPASSED"
        else:
            status = "PASSED"
        _PYTEST_TRACER.end_test(status)


def pytest_runtest_logreport(report: Any) -> None:
    """Capture phase outcomes while the protocol wrapper is still active."""
    if report.when in {"setup", "call", "teardown"}:
        phases = _PYTEST_PHASES.get(str(report.nodeid))
        if phases is not None and report.outcome in {"failed", "skipped"}:
            phases.append(report.outcome)
        if phases is not None and getattr(report, "wasxfail", False):
            phases.append("xpassed" if report.outcome == "passed" else "xfailed")


def pytest_sessionfinish(session: Any, exitstatus: int) -> None:
    """Write the audit report after the hook is inert; missing report fails closed."""
    global _PYTEST_TRACER
    if _PYTEST_TRACER is None:
        return
    report = _PYTEST_TRACER.stop()
    report["pytest_exit_status"] = exitstatus
    report["pytest_protocol_hook"] = "hookwrapper_whole_runtest_protocol"
    report["pytest_parallelism"] = "serial_required"
    output = Path(os.environ["CIR01_AUDIT_OUT"])
    _write_json(output, report)
    _PYTEST_TRACER = None


def _pytest_command(command: Sequence[str]) -> list[str]:
    """Load this plugin for pytest commands and reject parallel mode flags."""
    result = list(command)
    if not result or any(not isinstance(part, str) or "\x00" in part for part in result):
        raise ValueError("command must be a nonempty argument vector")
    if "-n" in result or any(arg.startswith("--numprocesses") for arg in result):
        raise ValueError("xdist/parallel pytest is unsupported")
    try:
        index = result.index("pytest", 1)
    except ValueError:
        index = 0 if Path(result[0]).name.startswith("pytest") else -1
    if index >= 0:
        if "tools.runtime_trace" not in result and "-p" not in result:
            result[index + 1:index + 1] = ["-p", "tools.runtime_trace"]
        elif "tools.runtime_trace" not in result:
            raise ValueError("pytest -p option present; explicitly load tools.runtime_trace")
    else:
        raise ValueError("only a synthetic pytest command is supported")
    return result


def _validate_synthetic_root(root: Path, output: Path) -> tuple[Path, Path]:
    requested_root = root.absolute()
    if requested_root.is_symlink():
        raise ValueError("synthetic project root cannot be a symlink")
    root = requested_root.resolve(strict=True)
    temp_root = Path(tempfile.gettempdir()).resolve(strict=True)
    if not root.is_relative_to(temp_root):
        raise ValueError("synthetic project must be inside the system temporary directory")
    if not root.is_dir():
        raise ValueError("synthetic project root must be a real directory")
    marker = root / SYNTHETIC_MARKER
    if marker.is_symlink() or not marker.is_file() or marker.read_text(encoding="utf-8") != SYNTHETIC_MARKER_CONTENT:
        raise ValueError("synthetic fixture marker missing or invalid")
    if (root / ".git").exists():
        raise ValueError("synthetic fixture must not be a Git checkout")
    output = output.absolute()
    if output.exists() or output.is_symlink():
        raise ValueError("trace output must be a new path")
    output_parent = output.parent.resolve(strict=True)
    if not output_parent.is_relative_to(temp_root):
        raise ValueError("trace output must be inside the system temporary directory")
    output = output_parent / output.name
    try:
        output.relative_to(root)
    except ValueError:
        pass
    else:
        raise ValueError("trace output must be outside the synthetic project")
    return root, output


def capture_synthetic(project_root: Path, output_dir: Path,
                      command: Sequence[str], *, strace_bin: str = "strace",
                      timeout_seconds: int = 120,
                      max_trace_bytes: int = DEFAULT_MAX_TRACE_BYTES) -> dict[str, Any]:
    """Run only an explicitly marked synthetic pytest fixture under strace.

    A captured trace is never a completeness proof: every returned report keeps
    ``trace_completeness=UNVERIFIABLE`` and ``prediction_eligible=false``.
    """
    root, output = _validate_synthetic_root(project_root, output_dir)
    if max_trace_bytes <= 0 or timeout_seconds <= 0:
        raise ValueError("trace limit and timeout must be positive")
    pytest_command = _pytest_command(command)
    tracer = shutil.which(strace_bin)
    if tracer is None:
        raise RuntimeError("strace is required; no Python-only fallback is allowed")
    output.mkdir(parents=True, exist_ok=False)
    trace_path = output / "process-tree.strace"
    audit_path = output / "python-audit.json"
    argv = [
        tracer, "-f", "-ttt", "-T", "-yy", "-s", "256",
        "-e", "trace=%process,%file,read,pread64,readv,preadv,mmap,mmap2,"
              "clock_gettime,clock_gettime64,gettimeofday,time,clock_nanosleep,"
              "nanosleep,getrandom,socket,connect,sendto,recvfrom,sendmsg,recvmsg",
        "-o", str(trace_path), "--", *pytest_command,
    ]
    # Do not inherit credentials, proxy settings, arbitrary Python startup hooks,
    # or other ambient variables. This harness only targets temporary fixtures.
    env = {
        "PATH": os.environ.get("PATH", "/usr/bin:/bin"),
        "LANG": "C.UTF-8",
        "LC_ALL": "C.UTF-8",
        "TZ": "UTC",
        "PYTEST_DISABLE_PLUGIN_AUTOLOAD": "1",
        "CIR01_AUDIT_OUT": str(audit_path),
        "CIR01_SYNTHETIC_ONLY": "1",
        "PYTHONPATH": str(Path(__file__).resolve().parents[1]),
    }
    version_result = subprocess.run([tracer, "--version"], stdin=subprocess.DEVNULL,
                                    stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                                    timeout=5, check=False)
    if version_result.returncode != 0:
        raise RuntimeError("strace version check failed")
    strace_version = (version_result.stdout or version_result.stderr).decode(
        "utf-8", errors="replace").strip()[:256]

    stdout_path = output / "synthetic.stdout"
    stderr_path = output / "synthetic.stderr"
    started = time.monotonic_ns()
    timed_out = False
    trace_limit_hit = False
    process = None
    with stdout_path.open("wb") as stdout_stream, stderr_path.open("wb") as stderr_stream:
        try:
            process = subprocess.Popen(argv, cwd=root, env=env, stdin=subprocess.DEVNULL,
                                       stdout=stdout_stream, stderr=stderr_stream)
            deadline = time.monotonic() + timeout_seconds
            while process.poll() is None:
                try:
                    if trace_path.stat().st_size > max_trace_bytes:
                        trace_limit_hit = True
                        process.kill()
                        break
                except FileNotFoundError:
                    pass
                if time.monotonic() >= deadline:
                    timed_out = True
                    process.kill()
                    break
                time.sleep(0.01)
            exit_code = process.wait(timeout=5)
        except subprocess.TimeoutExpired:
            if process is not None:
                process.kill()
                process.wait()
            exit_code = None
            timed_out = True
    duration_ns = time.monotonic_ns() - started

    stdout, stderr = stdout_path.read_bytes(), stderr_path.read_bytes()
    trace_bytes = trace_path.read_bytes() if trace_path.exists() else b""
    os_report = parse_os_trace(trace_bytes, max_bytes=max_trace_bytes,
                               process_exit=exit_code)
    if trace_limit_hit:
        os_report["truncated_or_over_limit"] = True
        os_report["coverage_diagnostics"].append("runtime_trace_byte_limit_reached_and_process_terminated")
    audit_report: dict[str, Any] | None = None
    audit_error = None
    if audit_path.is_file() and not audit_path.is_symlink():
        try:
            audit_report = json.loads(audit_path.read_text(encoding="utf-8"))
        except (OSError, UnicodeError, json.JSONDecodeError) as exc:
            audit_error = type(exc).__name__
    else:
        audit_error = "missing_audit_report"
    marker_records = audit_report.get("tests", {}) if isinstance(audit_report, dict) else {}
    markers_complete = (isinstance(marker_records, dict) and bool(marker_records)
                        and all(isinstance(record, dict)
                                and record.get("started") is True
                                and record.get("ended") is True
                                and record.get("outcome") in {
                                    "PASSED", "FAILED", "SKIPPED", "XFAILED", "XPASSED", "COMPLETED"}
                                for record in marker_records.values()))
    audit_valid = (isinstance(audit_report, dict)
                   and audit_report.get("schema") == SCHEMA
                   and audit_report.get("trace_completeness") == "UNVERIFIABLE"
                   and audit_report.get("prediction_eligible") is False
                   and audit_report.get("pytest_exit_status") == 0
                   and markers_complete
                   and not audit_report.get("observer_error")
                   and not audit_report.get("event_stream_truncated"))
    gaps = list(PERMANENT_GAPS)
    if os_report["truncated_or_over_limit"]:
        gaps.append("os_trace_truncated_or_over_limit")
    if os_report["coverage_diagnostics"]:
        gaps.extend(os_report["coverage_diagnostics"])
    if timed_out:
        gaps.append("synthetic_run_timed_out")
    if trace_limit_hit:
        gaps.append("configured_os_trace_limit_reached_process_terminated")
    if not audit_valid:
        gaps.append("python_audit_report_missing_invalid_or_incomplete")
    if exit_code not in (0,):
        gaps.append("synthetic_pytest_or_strace_did_not_exit_zero")
    report: dict[str, Any] = {
        "schema": SCHEMA,
        "capture_status": "CAPTURED_SYNTHETIC" if (exit_code == 0 and audit_valid and not os_report["coverage_diagnostics"] and not timed_out) else "UNVERIFIABLE",
        "synthetic_only": True,
        "command_executable_basename": Path(pytest_command[0]).name,
        "strace_version": strace_version,
        "process_exit": exit_code,
        "timed_out": timed_out,
        "duration_ns": duration_ns,
        "trace_completeness": "UNVERIFIABLE",
        "prediction_eligible": False,
        "pytest_audit_report_valid": bool(audit_valid),
        "python_audit": audit_report,
        "python_audit_error": audit_error,
        "os_process_tree": os_report,
        "artifacts": {
            "os_trace_sha256": sha256(trace_bytes),
            "os_trace_bytes": len(trace_bytes),
            "stdout_sha256": sha256(stdout),
            "stderr_sha256": sha256(stderr),
            "python_audit_sha256": sha256(audit_path.read_bytes()) if audit_path.is_file() else None,
        },
        "coverage_gaps": sorted(set(gaps)),
    }
    report["report_sha256"] = sha256(_json_bytes(report))
    _write_json(output / "runtime-trace-report.json", report)
    return report


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("project_root", type=Path)
    parser.add_argument("output_dir", type=Path)
    parser.add_argument("--timeout", type=int, default=120)
    parser.add_argument("--max-trace-bytes", type=int, default=DEFAULT_MAX_TRACE_BYTES)
    parser.add_argument("command", nargs=argparse.REMAINDER,
                        help="synthetic pytest argv after --")
    args = parser.parse_args(argv)
    command = args.command[1:] if args.command[:1] == ["--"] else args.command
    try:
        report = capture_synthetic(args.project_root, args.output_dir, command,
                                   timeout_seconds=args.timeout,
                                   max_trace_bytes=args.max_trace_bytes)
    except (OSError, ValueError, RuntimeError, subprocess.SubprocessError) as exc:
        # Exception messages intentionally omit command arguments and environment.
        print(f"UNVERIFIABLE: {type(exc).__name__}", file=sys.stderr)
        return 2
    print(json.dumps({key: report[key] for key in (
        "capture_status", "trace_completeness", "prediction_eligible",
        "coverage_gaps", "report_sha256")}, sort_keys=True))
    return 0 if report["capture_status"] == "CAPTURED_SYNTHETIC" else 2


if __name__ == "__main__":
    raise SystemExit(main())
