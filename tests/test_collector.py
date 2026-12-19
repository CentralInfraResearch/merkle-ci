import json
from pathlib import Path
import subprocess
import tempfile
import unittest
from unittest.mock import patch
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from tools import collect_profile


class CollectionCaptureTests(unittest.TestCase):
    def run_capture(self, *, write_trace=True, returncode=0):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        root = Path(temp.name) / "project"
        output = Path(temp.name) / "capture"
        root.mkdir()
        (root / "pyproject.toml").write_text("[tool.pytest.ini_options]\n", encoding="utf-8")

        captured_commands = []
        def fake_run(command, **kwargs):
            captured_commands.append(command)
            if command[:4] == ["git", "-C", str(root), "rev-parse"]:
                return subprocess.CompletedProcess(command, 0, stdout=b"a" * 40 + b"\n", stderr=b"")
            if command[:4] == ["git", "-C", str(root), "status"]:
                return subprocess.CompletedProcess(command, 0, stdout=b"", stderr=b"")
            (output / "collection.json").write_text(
                json.dumps({"nodeids": ["tests/test_a.py::test_a"]}), encoding="utf-8")
            (output / "collection-status.json").write_text(
                json.dumps({"exitstatus": 0, "collected": 1}), encoding="utf-8")
            if write_trace:
                (output / "collection.strace").write_text("execve(...)\n", encoding="utf-8")
            return subprocess.CompletedProcess(command, returncode, stdout=b"collected\n", stderr=b"")

        with patch.object(collect_profile.shutil, "which", side_effect=lambda name: f"/usr/bin/{name}"), \
             patch.object(collect_profile.subprocess, "run", side_effect=fake_run):
            result = collect_profile.collect(root, output)
        return result, output, captured_commands

    def test_collection_capture_is_bound_but_never_prediction_eligible(self):
        result, output, commands = self.run_capture()
        self.assertEqual(result["collection_status"], "CAPTURED")
        self.assertEqual(result["source_commit"], "a" * 40)
        self.assertEqual(result["nodeids"], ["tests/test_a.py::test_a"])
        self.assertFalse(result["prediction_eligible"])
        self.assertIn("no_test_level_runtime_trace_attribution", result["blocking_gaps"])
        self.assertEqual(json.loads((output / "collection-report.json").read_text())["trace_completeness"], "UNVERIFIED")
        command = commands[-1]
        self.assertIn("--unshare-net", command)
        self.assertIn("--tmpfs", command)
        self.assertIn("/tmp/out", command)
        self.assertEqual(command[command.index("--bind") + 2], "/tmp/out")

    def test_missing_trace_fails_collection_closed(self):
        result, _, _ = self.run_capture(write_trace=False)
        self.assertEqual(result["collection_status"], "UNVERIFIABLE")
        self.assertIsNone(result["nodeids"])
        self.assertFalse(result["prediction_eligible"])

    def test_nonzero_pytest_exit_fails_collection_closed(self):
        result, _, _ = self.run_capture(returncode=1)
        self.assertEqual(result["collection_status"], "UNVERIFIABLE")
        self.assertIsNone(result["nodeids"])


if __name__ == "__main__":
    unittest.main()
