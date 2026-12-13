"""Synthetic controls for selected runtime observations and tracer blind spots."""
from __future__ import annotations

import json
import mmap
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import time
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from tools import runtime_trace


class RuntimeTraceUnitTests(unittest.TestCase):
    def test_python_audit_observes_real_open_subprocess_and_local_socket_operations(self):
        tracer = runtime_trace.RuntimeTracer()
        with tempfile.TemporaryDirectory() as directory:
            data = Path(directory) / "input.txt"
            data.write_text("synthetic-input\n", encoding="utf-8")
            tracer.start()
            tracer.begin_test("synthetic::test_actual_operations")
            self.assertEqual(data.read_text(encoding="utf-8"), "synthetic-input\n")
            child = subprocess.run(
                [sys.executable, "-c", "print('synthetic-child')"],
                check=True, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                text=True,
            )
            self.assertEqual(child.stdout.strip(), "synthetic-child")
            import socket
            left, right = socket.socketpair()
            try:
                # Socket creation itself is a permitted positive audit control;
                # this sandbox may prohibit send/receive syscalls.
                self.assertIsNotNone(left.fileno())
                self.assertIsNotNone(right.fileno())
            finally:
                left.close()
                right.close()
            tracer.end_test("PASSED")
            report = tracer.stop()

        events = report["python_audit_events"]
        scoped = [event for event in events if event["test_id"] == "synthetic::test_actual_operations"]
        self.assertTrue(any(event["kind"] == "file_open_attempt" and event["path"] == str(data)
                            for event in scoped))
        self.assertTrue(any(event["kind"] == "process_start_attempt" for event in scoped))
        self.assertTrue(any(event["kind"] == "network_operation" for event in scoped))
        self.assertFalse(any(event["kind"] == "file_read" for event in scoped),
                         "Python audit hook does not claim to observe read(2) contents")
        self.assertEqual(report["trace_completeness"], "UNVERIFIABLE")
        self.assertFalse(report["prediction_eligible"])

    @unittest.skipUnless(runtime_trace.pytest is not None,
                         "pytest is not installed in the current interpreter")
    def test_pytest_protocol_wrapper_covers_fixture_setup_and_teardown(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory) / "synthetic-project"
            root.mkdir()
            (root / runtime_trace.SYNTHETIC_MARKER).write_text(
                runtime_trace.SYNTHETIC_MARKER_CONTENT, encoding="utf-8")
            (root / "fixture.txt").write_text("fixture-data\n", encoding="utf-8")
            (root / "conftest.py").write_text(
                "from pathlib import Path\n"
                "import pytest\n"
                "@pytest.fixture(autouse=True)\n"
                "def observed_fixture():\n"
                "    Path('fixture.txt').read_text()\n"
                "    yield\n"
                "    Path('fixture.txt').read_text()\n",
                encoding="utf-8",
            )
            (root / "test_synthetic.py").write_text(
                "from pathlib import Path\n"
                "def test_reads_synthetic_input():\n"
                "    assert Path('fixture.txt').read_text() == 'fixture-data\\n'\n",
                encoding="utf-8",
            )
            audit_path = Path(directory) / "audit.json"
            env = {
                "PATH": os.environ.get("PATH", "/usr/bin:/bin"),
                "LANG": "C.UTF-8", "LC_ALL": "C.UTF-8", "TZ": "UTC",
                "PYTEST_DISABLE_PLUGIN_AUTOLOAD": "1",
                "CIR01_AUDIT_OUT": str(audit_path),
                "CIR01_SYNTHETIC_ONLY": "1",
                "PYTHONPATH": str(Path(__file__).resolve().parents[1]),
            }
            completed = subprocess.run(
                [sys.executable, "-m", "pytest", "-q", "-p", "tools.runtime_trace"],
                cwd=root, env=env, stdin=subprocess.DEVNULL,
                stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, check=False,
            )
            self.assertEqual(completed.returncode, 0, completed.stdout + completed.stderr)
            report = json.loads(audit_path.read_text(encoding="utf-8"))
            self.assertEqual(report["pytest_protocol_hook"], "hookwrapper_whole_runtest_protocol")
            self.assertEqual(report["tests"]["test_synthetic.py::test_reads_synthetic_input"]["outcome"], "PASSED")
            self.assertTrue(report["tests"]["test_synthetic.py::test_reads_synthetic_input"]["ended"])
            fixture_events = [event for event in report["python_audit_events"]
                              if event.get("path") == str(root / "fixture.txt")]
            self.assertGreaterEqual(len(fixture_events), 3)
            self.assertTrue(all(event["test_id"] == "test_synthetic.py::test_reads_synthetic_input"
                                for event in fixture_events),
                            "whole protocol wrapper must include fixture setup, test, and teardown")
            self.assertEqual(report["trace_completeness"], "UNVERIFIABLE")
            self.assertFalse(report["prediction_eligible"])

    def test_module_import_preopened_fd_and_clock_calls_are_declared_blind_spots(self):
        # These are actual safe operations, not synthetic sys.audit() calls.
        # A pre-opened FD is opened outside the test interval and consumed with
        # os.read; VDSO clock reads may bypass syscall tracing entirely.
        with tempfile.TemporaryDirectory() as directory:
            data = Path(directory) / "preopened.txt"
            data.write_bytes(b"mapped-and-fd-data")
            descriptor = os.open(data, os.O_RDONLY)
            self.addCleanup(os.close, descriptor)
            tracer = runtime_trace.RuntimeTracer()
            tracer.start()
            tracer.begin_test("synthetic::test_fd_mmap_clock")
            self.assertEqual(os.read(descriptor, 7), b"mapped-")
            with data.open("rb") as stream:
                with mmap.mmap(stream.fileno(), 0, access=mmap.ACCESS_READ) as mapped:
                    self.assertEqual(mapped[:6], b"mapped")
            clock_values = (time.time_ns(), time.monotonic_ns())
            self.assertTrue(all(type(value) is int for value in clock_values))
            # Audit events are notifications, not authenticated proof: user
            # code can emit one without performing the corresponding open.
            spoofed = str(Path(directory) / "never-opened.txt")
            sys.audit("open", spoofed, "r", 0)
            report = tracer.stop()
            scoped = [event for event in report["python_audit_events"]
                      if event["test_id"] == "synthetic::test_fd_mmap_clock"]
            self.assertFalse(any(event["kind"] == "file_read" for event in scoped))
            self.assertFalse(any("clock" in event["event"] for event in scoped))
            self.assertTrue(any(event["kind"] == "file_open_attempt" for event in scoped))
            self.assertTrue(any(event.get("path") == spoofed for event in scoped))
            self.assertFalse(Path(spoofed).exists(), "audit notification must not imply a real open")
            self.assertIn("python_audit_events_are_selected_events_not_a_complete_syscall_trace",
                          report["coverage_gaps"])
            self.assertFalse(report["prediction_eligible"])

        self.assertIn("preopened_fd_reads_are_not_reliably_bound_to_the_file_or_test",
                      runtime_trace.PERMANENT_GAPS)
        self.assertIn("strace_cannot_prove_vdso_clock_reads_or_all_clock_semantics",
                      runtime_trace.PERMANENT_GAPS)
        self.assertIn("mmap_records_mapping_requests_not_page_fault_bytes_or_consumed_contents",
                      runtime_trace.PERMANENT_GAPS)
        self.assertIn("exec_descendants_are_seen_by_strace_but_not_proven_test_attributed",
                      runtime_trace.PERMANENT_GAPS)
        self.assertIn("trace_size_or_missing_terminator_detects_some_truncation_not_all_loss",
                      runtime_trace.PERMANENT_GAPS)

    def test_os_trace_parser_observes_positive_synthetic_syscall_controls(self):
        sample = (
            b"410  1700000000.000001 openat(AT_FDCWD, '/tmp/input', O_RDONLY) = 3</tmp/input>\n"
            b"410  1700000000.000002 read(3</tmp/input>, 'abc', 3) = 3\n"
            b"410  1700000000.000003 mmap(NULL, 4096, PROT_READ, MAP_PRIVATE, 3, 0) = 0x1000\n"
            b"410  1700000000.000004 clone(child_stack=NULL, flags=SIGCHLD) = 411\n"
            b"410  1700000000.000005 execve('/usr/bin/python3', ['python3'], 0x0) = 0\n"
            b"410  1700000000.000006 clock_gettime(CLOCK_REALTIME, {tv_sec=1, tv_nsec=2}) = 0\n"
            b"410  1700000000.000007 getrandom(0x1, 8, 0) = 8\n"
            b"410  1700000000.000008 socket(AF_UNIX, SOCK_STREAM, 0) = 4\n"
            b"410  1700000000.000009 +++ exited with 0 +++\n"
            b"411  1700000000.000010 +++ exited with 0 +++\n"
        )
        report = runtime_trace.parse_os_trace(sample)
        self.assertEqual(report["completeness"], "UNVERIFIABLE")
        self.assertEqual(report["observed_pid_count"], 2)
        self.assertEqual(report["terminal_pid_count"], 2)
        self.assertEqual(report["process_tree_syscall_count"], 2)
        self.assertTrue(all(report["observed_categories"].values()))

    def test_trace_truncation_and_missing_terminator_are_fail_closed(self):
        oversized = runtime_trace.parse_os_trace(b"1 openat(\n" * 20, max_bytes=8)
        self.assertTrue(oversized["truncated_or_over_limit"])
        self.assertIn("trace_exceeds_configured_byte_limit", oversized["coverage_diagnostics"])
        partial = runtime_trace.parse_os_trace(b"1 read(3, 'x', 1) = 1")
        self.assertTrue(partial["truncated_or_over_limit"])
        self.assertIn("trace_missing_final_newline_or_was_truncated", partial["coverage_diagnostics"])
        self.assertEqual(partial["completeness"], "UNVERIFIABLE")

    def test_runner_requires_explicit_non_git_synthetic_fixture(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory) / "project"
            root.mkdir()
            output = Path(directory) / "out"
            with self.assertRaisesRegex(ValueError, "synthetic fixture marker"):
                runtime_trace._validate_synthetic_root(root, output)
            (root / runtime_trace.SYNTHETIC_MARKER).write_text(
                runtime_trace.SYNTHETIC_MARKER_CONTENT, encoding="utf-8")
            (root / ".git").mkdir()
            with self.assertRaisesRegex(ValueError, "must not be a Git checkout"):
                runtime_trace._validate_synthetic_root(root, output)


@unittest.skipUnless(shutil.which("strace"), "strace unavailable in this environment")
class RealStraceSyntheticIntegrationTests(unittest.TestCase):
    def test_real_os_trace_sees_file_reads_and_descendant_exec_but_stays_ineligible(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory) / "synthetic-project"
            root.mkdir()
            (root / runtime_trace.SYNTHETIC_MARKER).write_text(
                runtime_trace.SYNTHETIC_MARKER_CONTENT, encoding="utf-8")
            (root / "data.txt").write_text("controlled-data\n", encoding="utf-8")
            (root / "test_trace.py").write_text(
                "from pathlib import Path\n"
                "import mmap, os, subprocess, sys, time\n"
                "PREOPENED = os.open('data.txt', os.O_RDONLY)\n"
                "def test_file_and_child_reads():\n"
                "    assert Path('data.txt').read_text() == 'controlled-data\\n'\n"
                "    assert os.read(PREOPENED, 4) == b'cont'\n"
                "    with open('data.txt', 'rb') as stream:\n"
                "        with mmap.mmap(stream.fileno(), 0, access=mmap.ACCESS_READ) as view:\n"
                "            assert view[:4] == b'cont'\n"
                "    assert type(time.time_ns()) is int\n"
                "    assert type(time.monotonic_ns()) is int\n"
                "    result = subprocess.run([sys.executable, '-c', \"from pathlib import Path; assert Path('data.txt').read_text() == 'controlled-data\\\\n'\"], check=True)\n"
                "    assert result.returncode == 0\n",
                encoding="utf-8",
            )
            output = Path(directory) / "capture"
            result = runtime_trace.capture_synthetic(
                root, output, [sys.executable, "-m", "pytest", "-q"], timeout_seconds=30,
            )
            if result["capture_status"] == "UNVERIFIABLE":
                # Local restricted hosts may fail closed. The required CI gate
                # sets this flag and must prove a real positive OS capture.
                self.assertEqual(result["trace_completeness"], "UNVERIFIABLE")
                self.assertFalse(result["prediction_eligible"])
                self.assertIn("synthetic_pytest_or_strace_did_not_exit_zero",
                              result["coverage_gaps"])
                if os.environ.get("CIR01_REQUIRE_POSITIVE_TRACE") == "1":
                    self.fail("required positive OS-tracer control returned UNVERIFIABLE: "
                              + json.dumps(result, indent=2))
                return
            self.assertEqual(result["capture_status"], "CAPTURED_SYNTHETIC",
                             json.dumps(result, indent=2))
            self.assertGreater(result["os_process_tree"]["syscall_counts"].get("openat", 0), 0)
            self.assertGreater(result["os_process_tree"]["syscall_counts"].get("read", 0), 0)
            self.assertGreater(result["os_process_tree"]["syscall_counts"].get("mmap", 0), 0)
            self.assertGreater(result["os_process_tree"]["syscall_counts"].get("execve", 0), 0)
            self.assertEqual(result["trace_completeness"], "UNVERIFIABLE")
            self.assertFalse(result["prediction_eligible"])
            self.assertIn("exec_descendants_are_seen_by_strace_but_not_proven_test_attributed",
                          result["coverage_gaps"])


if __name__ == "__main__":
    unittest.main()