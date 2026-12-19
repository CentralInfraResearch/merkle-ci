import json
import os
from pathlib import Path
import subprocess
import tempfile
import unittest
from unittest.mock import patch
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from tools import collect_profile


class CollectionCaptureTests(unittest.TestCase):
    def run_capture(self, *, write_trace=True, returncode=0,
                    network_namespace="net:[child-test]", network_mode="bwrap",
                    interfaces=None, routes=None):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        root = Path(temp.name) / "project"
        output = Path(temp.name) / "capture"
        root.mkdir()
        (root / "pyproject.toml").write_text("[tool.pytest.ini_options]\n", encoding="utf-8")

        captured_commands = []
        interfaces = ["lo"] if interfaces is None else interfaces
        routes = {"/proc/net/route": [], "/proc/net/ipv6_route": []} if routes is None else routes
        def fake_run(command, **kwargs):
            captured_commands.append(command)
            if command[:4] == ["git", "-C", str(root), "rev-parse"]:
                return subprocess.CompletedProcess(command, 0, stdout=b"a" * 40 + b"\n", stderr=b"")
            if command[:4] == ["git", "-C", str(root), "status"]:
                return subprocess.CompletedProcess(command, 0, stdout=b"", stderr=b"")
            if command[0] == "/usr/bin/docker" and command[1:3] == ["image", "inspect"]:
                return subprocess.CompletedProcess(command, 0, stdout="sha256:" + "a" * 64 + "\n", stderr="")
            if "/usr/bin/docker" in command and command[-2:] == ["strace", "--version"]:
                return subprocess.CompletedProcess(command, 0, stdout="strace -- version 6.12\n", stderr="")
            if command[-1:] == ["--version"] and command[0].endswith("strace"):
                return subprocess.CompletedProcess(command, 0, stdout="strace -- version 6.12\n", stderr="")
            (output / "collection.json").write_text(
                json.dumps({"nodeids": ["tests/test_a.py::test_a"]}), encoding="utf-8")
            (output / "collection-status.json").write_text(
                json.dumps({"exitstatus": 0, "collected": 1,
                            "network_namespace": network_namespace,
                            "network_interfaces": interfaces,
                            "network_routes": routes}), encoding="utf-8")
            if write_trace:
                (output / "collection.strace").write_text("execve(...)\n", encoding="utf-8")
            return subprocess.CompletedProcess(command, returncode, stdout=b"collected\n", stderr=b"")

        with patch.dict(os.environ, {"CIR01_NETWORK_ISOLATION": network_mode}), \
             patch.object(collect_profile.shutil, "which", side_effect=lambda name: f"/usr/bin/{name}"), \
             patch.object(collect_profile.os, "readlink", return_value="net:[host-test]"), \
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
        self.assertTrue(result["network_namespace_isolated"])
        self.assertEqual(json.loads((output / "collection-report.json").read_text())["trace_completeness"], "UNVERIFIED")
        command = commands[-1]
        self.assertIn("--unshare-net", command)
        self.assertIn("--tmpfs", command)
        self.assertIn("/tmp/out", command)
        self.assertEqual(command[command.index("--bind") + 2], "/tmp/out")

    def test_docker_network_none_mode_uses_read_only_no_capability_container(self):
        with patch.dict(os.environ, {"CIR01_COLLECTION_IMAGE": "cir01-test:ci"}):
            result, _, commands = self.run_capture(network_mode="docker-network-none")
        self.assertEqual(result["collection_status"], "CAPTURED")
        inspect, version, command = [item for item in commands if item[0] == "/usr/bin/docker"]
        self.assertEqual(inspect[1:3], ["image", "inspect"])
        self.assertIn("--network", command)
        self.assertEqual(command[command.index("--network") + 1], "none")
        self.assertIn("--read-only", command)
        self.assertEqual(command[command.index("--cap-drop") + 1], "ALL")
        self.assertIn("--security-opt", command)
        self.assertEqual(command[command.index("cir01-test:ci") + 1], "strace")
        self.assertEqual(version[-2:], ["strace", "--version"])

    def test_collection_fails_closed_when_network_namespace_is_not_distinct(self):
        result, _, _ = self.run_capture(network_namespace="net:[host-test]")
        self.assertEqual(result["collection_status"], "UNVERIFIABLE")
        self.assertFalse(result["network_namespace_isolated"])

    def test_collection_fails_closed_when_namespace_has_external_interface_or_route(self):
        result, _, _ = self.run_capture(interfaces=["lo", "eth0"])
        self.assertEqual(result["collection_status"], "UNVERIFIABLE")
        result, _, _ = self.run_capture(routes={"/proc/net/route": ["default"],
                                                "/proc/net/ipv6_route": []})
        self.assertEqual(result["collection_status"], "UNVERIFIABLE")
        result, _, _ = self.run_capture(routes={"/proc/net/route": [],
                                                "/proc/net/ipv6_route": None})
        self.assertEqual(result["collection_status"], "UNVERIFIABLE")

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
