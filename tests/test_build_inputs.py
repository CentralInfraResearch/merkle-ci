"""Synthetic end-to-end controls for evidence-derived DC-001 inputs."""
from __future__ import annotations

import ast
import hashlib
import io
import json
import os
import platform
from pathlib import Path
import shutil
import statistics
import subprocess
import sys
import tempfile
import time
import unittest
import xml.etree.ElementTree as ET
import zipfile
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from tools import build_inputs as builder
from tools import dc_001 as dc
from tools import cost_measure, runtime_evidence, runtime_trace

PYTEST_BIN = os.environ.get("CIR01_TEST_PYTEST", "pytest")
ACCEPTED_PREDICT_AST_SHA256 = "424078b83d742ba8be08bfa4abf86cd41f19ad2e42153084123b10c2ad03da3f"
P23_IMPLEMENTATION_FILES = (
    ".github/workflows/research-integrity.yml",
    "tools/build_inputs.py", "tools/collect_profile.py", "tools/cost_measure.py",
    "tools/dc_001.py", "tools/runtime_evidence.py", "tools/runtime_trace.py",
    "tests/test_build_inputs.py", "tests/test_dc_001.py", "tests/test_runtime_trace.py",
    "experiments/protocols/CIR-01-DC-001.md",
    "experiments/protocols/CIR-01-EXP-001-v1.2.md",
)


def sha(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def run(command, *, cwd=None):
    return subprocess.run(command, cwd=cwd, check=True, stdout=subprocess.PIPE,
                          stderr=subprocess.PIPE, text=True)


class CollectedInputBuilderTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(prefix="cir01-p22-")
        self.addCleanup(self.temp.cleanup)
        self.base = Path(self.temp.name)
        self.artifact = builder._wheel_bytes("synthetic-dep", "1.0.0", {
            "synthetic_dep/__init__.py": b"VALUE = 1\n"})
        self.artifact_name = "synthetic_dep-1.0.0-py3-none-any.whl"

    def project(self, name="p", *, value=7, irrelevant=1, with_dep=True,
                uv_digest_mismatch=False, build_digest_mismatch=False,
                initializer=None, value_module=None, test_source=None,
                independent_test=False, runtime_fixture=False):
        root = self.base / name
        (root / "tests").mkdir(parents=True)
        (root / "demo_pkg").mkdir()
        (root / "dependency-artifacts").mkdir()
        (root / "demo_pkg/__init__.py").write_text(
            initializer if initializer is not None else "from .value import value\n", encoding="utf-8")
        (root / "demo_pkg/value.py").write_text(
            value_module if value_module is not None else f"def value():\n    return {value}\n",
            encoding="utf-8")
        (root / "demo_pkg/unused.py").write_text(f"VALUE = {irrelevant}\n", encoding="utf-8")
        (root / "tests/test_value.py").write_text(
            test_source if test_source is not None else
            "from demo_pkg import value\n"
            "def test_value():\n"
            "    assert value() in (7, 8)\n", encoding="utf-8")
        packages = ["demo_pkg"]
        if independent_test:
            (root / "independent_pkg").mkdir()
            (root / "independent_pkg/__init__.py").write_text("from .worker import value\n", encoding="utf-8")
            (root / "independent_pkg/worker.py").write_text("def value(): return 1\n", encoding="utf-8")
            (root / "tests/test_unrelated.py").write_text(
                "from independent_pkg.worker import value\n"
                "def test_unrelated(): assert value() == 1\n", encoding="utf-8")
            packages.append("independent_pkg")
        if runtime_fixture:
            (root / "pytest.ini").write_text("[pytest]\ntestpaths = tests\n", encoding="utf-8")
            (root / "tests/conftest.py").write_text(
                "import pytest\n"
                "@pytest.fixture\n"
                "def shared_config_text():\n"
                "    with open('pytest.ini', 'r', encoding='utf-8') as stream:\n"
                "        return stream.read()\n", encoding="utf-8")
            (root / "tests/test_value.py").write_text(
                "from demo_pkg import value\n"
                "def test_value(shared_config_text):\n"
                "    assert '[pytest]' in shared_config_text\n"
                "    assert value() in (7, 8)\n", encoding="utf-8")
            if independent_test:
                (root / "tests/test_unrelated.py").write_text(
                    "from independent_pkg.worker import value\n"
                    "def test_unrelated(shared_config_text):\n"
                    "    assert '[pytest]' in shared_config_text\n"
                    "    assert value() == 1\n", encoding="utf-8")
        deps = ["synthetic-dep==1.0.0"] if with_dep else []
        dependencies_toml = "dependencies = [\"synthetic-dep==1.0.0\"]\n" if with_dep else ""
        (root / "pyproject.toml").write_text(
            "[project]\nname = \"synthetic-app\"\nversion = \"1.0.0\"\n"
            + dependencies_toml
            + "\n[tool.pytest.ini_options]\ntestpaths = [\"tests\"]\n"
            + "\n[tool.cir01.synthetic]\npackages = " + json.dumps(packages) + "\n",
            encoding="utf-8")
        (root / "uv.lock").write_text(
            "version = 1\nrevision = 3\nrequires-python = \">=3.13\"\n\n"
            "[[package]]\nname = \"synthetic-app\"\nversion = \"1.0.0\"\nsource = { virtual = true }\n\n"
            + ("[[package]]\nname = \"synthetic-dep\"\nversion = \"1.0.0\"\n"
               "source = { registry = \"https://example.invalid/simple\" }\n"
               "wheels = [{ url = \"https://example.invalid/files/synthetic_dep-1.0.0-py3-none-any.whl\", "
               f"hash = \"sha256:{'0' * 64 if uv_digest_mismatch else sha(self.artifact)}\" }}]\n" if with_dep else ""),
            encoding="utf-8")
        if with_dep:
            (root / "dependency-artifacts" / self.artifact_name).write_bytes(self.artifact)
            artifact_entries = [{"name": "synthetic-dep", "version": "1.0.0",
                                 "filename": self.artifact_name, "sha256": sha(self.artifact)}]
        else:
            artifact_entries = []
        (root / "dependency-artifacts.lock.json").write_text(json.dumps({
            "schema": builder.DEPENDENCY_LOCK_SCHEMA, "artifacts": artifact_entries
        }, sort_keys=True) + "\n", encoding="utf-8")
        (root / "build.lock.json").write_text(json.dumps({
            "schema": builder.BUILD_LOCK_SCHEMA,
            "backend": "cir01-synthetic-wheel-builder/v1",
            "builder_sha256": ("0" * 64 if build_digest_mismatch else
                               sha((ROOT / "tools/build_inputs.py").read_bytes())),
            "requirements": [],
        }, sort_keys=True) + "\n", encoding="utf-8")
        run(["git", "init", "-q", str(root)])
        run(["git", "-C", str(root), "config", "user.name", "Synthetic Test"])
        run(["git", "-C", str(root), "config", "user.email", "synthetic@example.invalid"])
        run(["git", "-C", str(root), "add", "."])
        run(["git", "-C", str(root), "commit", "-qm", "fixture"])
        return root

    def test_package_initializer_change_reruns_only_its_dependent_test(self):
        initializer_v1 = "EXPECTED = 7\n"
        initializer_v2 = "EXPECTED = 8\n"
        value_module = "from . import EXPECTED\ndef value(): return EXPECTED\n"
        test_source = "from demo_pkg.value import value\ndef test_value(): assert value() == 7\n"
        parent_root = self.project("initializer-parent", initializer=initializer_v1,
                                   value_module=value_module, test_source=test_source,
                                   independent_test=True)
        child_root = self.project("initializer-child", initializer=initializer_v2,
                                  value_module=value_module, test_source=test_source,
                                  independent_test=True)
        parent_files = set(subprocess.check_output(
            ["git", "-C", str(parent_root), "ls-files", "-z"]).split(b"\0")) - {b""}
        child_files = set(subprocess.check_output(
            ["git", "-C", str(child_root), "ls-files", "-z"]).split(b"\0")) - {b""}
        self.assertEqual(parent_files, child_files)
        for raw_path in sorted(parent_files):
            path = raw_path.decode("utf-8")
            if path != "demo_pkg/__init__.py":
                self.assertEqual((parent_root / path).read_bytes(), (child_root / path).read_bytes(), path)

        def synthetic_env(root):
            return {"PATH": os.environ.get("PATH", ""), "PYTHONPATH": str(root),
                    "PYTEST_DISABLE_PLUGIN_AUTOLOAD": "1", "PYTHONDONTWRITEBYTECODE": "1"}

        parent_run = subprocess.run([PYTEST_BIN, "-q", "tests/test_value.py"], cwd=parent_root,
                                    env=synthetic_env(parent_root), stdout=subprocess.PIPE,
                                    stderr=subprocess.PIPE, text=True, check=False)
        child_run = subprocess.run([PYTEST_BIN, "-q", "tests/test_value.py"], cwd=child_root,
                                   env=synthetic_env(child_root), stdout=subprocess.PIPE,
                                   stderr=subprocess.PIPE, text=True, check=False)
        self.assertEqual(parent_run.returncode, 0, parent_run.stdout + parent_run.stderr)
        self.assertNotEqual(child_run.returncode, 0, child_run.stdout + child_run.stderr)
        unrelated_run = subprocess.run([PYTEST_BIN, "-q", "tests/test_unrelated.py"], cwd=child_root,
                                       env=synthetic_env(child_root), stdout=subprocess.PIPE,
                                       stderr=subprocess.PIPE, text=True, check=False)
        self.assertEqual(unrelated_run.returncode, 0, unrelated_run.stdout + unrelated_run.stderr)

        parent, _, _ = self.build(parent_root)
        child, _, _ = self.build(child_root)
        affected = "tests/test_value.py::test_value"
        unrelated = "tests/test_unrelated.py::test_unrelated"
        closure_paths = {item["path"] for item in parent["tests"][affected]["files"]}
        self.assertIn("demo_pkg/__init__.py", closure_paths)
        for key in dc.GLOBAL_KEYS:
            self.assertEqual(parent[key], child[key], key)
        self.assertEqual(parent["dependency_artifacts"], child["dependency_artifacts"])
        self.assertNotEqual(parent["wheel"]["artifact_sha256"], child["wheel"]["artifact_sha256"])

        prediction = dc.predict(self.add_synthetic_parent_receipts(parent), child)
        self.assertEqual(prediction["decisions"][affected]["decision"], "RERUN")
        self.assertEqual(prediction["decisions"][unrelated]["decision"], "REUSE")

    @staticmethod
    def add_synthetic_parent_receipts(snapshot):
        snapshot = json.loads(json.dumps(snapshot))
        test_ids = sorted(snapshot["tests"])
        policy_sha = sha(b"synthetic closed-world test oracle v1")
        trace_payload = {"scope": "synthetic fixture only", "revision": snapshot["revision"],
                         "test_ids": test_ids, "dynamic_inputs": {test_id: {} for test_id in test_ids}}
        trace_sha = dc.digest(trace_payload)
        for test_id, test in snapshot["tests"].items():
            runs = [{"run": i, "status": "PASSED",
                     "result_sha256": sha(f"{test_id}:{i}:PASSED".encode())}
                    for i in (1, 2, 3)]
            test.update({"complete": True, "status": "PASSED", "node_id": test_id,
                         "result_runs": runs, "result_sha256": dc.digest(runs)})
        snapshot["evidence"] = {"complete": True,
                                "sha256": dc.digest({"revision": snapshot["revision"],
                                                     "test_ids": test_ids,
                                                     "suite_sha256": snapshot["suite_sha256"]})}
        snapshot["trace"] = {"coverage": "complete", "sha256": trace_sha,
                             "policy_sha256": policy_sha,
                             "tests": {test_id: {} for test_id in test_ids}}
        return snapshot

    def build(self, root):
        out = self.base / (root.name + "-out")
        provenance = builder.build_input(root, out, pytest_bin=PYTEST_BIN)
        snapshot = json.loads((out / "decision-input.json").read_text())
        return snapshot, provenance, out

    def test_p23_cost_recorder_does_not_invent_unmeasured_categories(self):
        recorder = cost_measure.CostRecorder()
        with recorder.measure("setup"):
            pass
        report = recorder.report()
        self.assertIn("collection", report["unmeasured_categories"])
        self.assertNotIn("collection", report["measured_categories"])
        with self.assertRaisesRegex(ValueError, "unmeasured preregistered cost categories"):
            recorder.report(require_all=True)
        with self.assertRaisesRegex(ValueError, "duplicate measured cost category"):
            with recorder.measure("setup"):
                pass

    def _minimal_runtime_evidence_fixture(self, name):
        root = self.project(name)
        node_id = "tests/test_value.py::test_value"
        revision = subprocess.check_output(
            ["git", "-C", str(root), "rev-parse", "HEAD"], text=True).strip()
        static_inputs = {node_id: dc.static_closure(root, "tests/test_value.py")["files"]}
        snapshot = {"schema": dc.SCHEMA, "revision": revision,
                    "tests": {node_id: {"files": static_inputs[node_id]}}}
        capture = self.base / f"{name}-capture"
        capture.mkdir()
        files = {
            "process-tree.strace": b"100 openat(AT_FDCWD, 'tests/test_value.py', O_RDONLY) = 3\n",
            "synthetic.stdout": b"1 passed\n",
            "synthetic.stderr": b"",
        }
        audit = {"schema": runtime_trace.SCHEMA,
                 "trace_completeness": "UNVERIFIABLE", "prediction_eligible": False,
                 "tests": {node_id: {"started": True, "ended": True, "outcome": "PASSED",
                                     "start_pid": 100, "started_wall_ns": 1,
                                     "end_pid": 100, "ended_wall_ns": 2}},
                 "python_audit_events": [{"test_id": node_id,
                                          "path": str(root / "demo_pkg/value.py"),
                                          "event": "open"}]}
        files["python-audit.json"] = runtime_trace._json_bytes(audit)
        for filename, data in files.items():
            (capture / filename).write_bytes(data)
        report_body = {
            "schema": runtime_trace.SCHEMA, "synthetic_only": True,
            "trace_completeness": "UNVERIFIABLE", "prediction_eligible": False,
            "artifacts": {
                "os_trace_sha256": sha(files["process-tree.strace"]),
                "python_audit_sha256": sha(files["python-audit.json"]),
                "stdout_sha256": sha(files["synthetic.stdout"]),
                "stderr_sha256": sha(files["synthetic.stderr"]),
            },
        }
        report = {**report_body, "report_sha256": sha(runtime_trace._json_bytes(report_body))}
        report_bytes = runtime_trace._json_bytes(report)
        (capture / "runtime-trace-report.json").write_bytes(report_bytes)
        return root, capture, static_inputs, snapshot, node_id, report_bytes, files["python-audit.json"]

    def test_p23_report_digest_and_parse_share_one_immutable_read(self):
        root, capture, static_inputs, snapshot, _, original, audit_bytes = \
            self._minimal_runtime_evidence_fixture("p23-report-read-once")
        report_path = capture / "runtime-trace-report.json"
        changed_body = {"schema": runtime_trace.SCHEMA, "synthetic_only": True,
                        "trace_completeness": "COMPLETE", "prediction_eligible": True,
                        "artifacts": {"os_trace_sha256": sha(b"changed"),
                                      "python_audit_sha256": sha(audit_bytes),
                                      "stdout_sha256": sha(b"1 passed\n"),
                                      "stderr_sha256": sha(b"")}}
        changed = runtime_trace._json_bytes({
            **changed_body, "report_sha256": sha(runtime_trace._json_bytes(changed_body))})
        read_bytes = Path.read_bytes
        read_text = Path.read_text
        swapped = False

        def mutate_after_read(path, data):
            nonlocal swapped
            if path == report_path and not swapped:
                swapped = True
                Path.write_bytes(path, changed)
            return data

        def hooked_read_bytes(path):
            return mutate_after_read(path, read_bytes(path))

        def hooked_read_text(path, *args, **kwargs):
            data = read_text(path, *args, **kwargs)
            if path == report_path and not swapped:
                mutate_after_read(path, data.encode(kwargs.get("encoding") or "utf-8"))
            return data

        with patch.object(Path, "read_bytes", hooked_read_bytes), \
                patch.object(Path, "read_text", hooked_read_text):
            binding = runtime_evidence.bind_capture(
                root, capture, static_inputs=static_inputs, phase="PARENT_EVIDENCE",
                source_revision=snapshot["revision"], input_snapshot=snapshot)
        self.assertTrue(swapped)
        self.assertEqual(binding["raw_artifacts"]["runtime-trace-report.json"]["sha256"], sha(original))
        self.assertEqual((capture / "runtime-trace-report.json").read_bytes(), changed)
        self.assertEqual(binding["trace_completeness"], "UNVERIFIABLE")
        self.assertFalse(binding["prediction_eligible"])

    def test_p23_audit_digest_and_json_share_one_immutable_read(self):
        root, capture, static_inputs, snapshot, node_id, _, original = \
            self._minimal_runtime_evidence_fixture("p23-audit-read-once")
        audit_path = capture / "python-audit.json"
        changed_audit = json.loads(original)
        changed_audit["tests"][node_id]["outcome"] = "FAILED"
        changed = runtime_trace._json_bytes(changed_audit)
        read_bytes = Path.read_bytes
        swapped = False

        def hooked_read_bytes(path):
            nonlocal swapped
            data = read_bytes(path)
            if path == audit_path and not swapped:
                swapped = True
                Path.write_bytes(path, changed)
            return data

        with patch.object(Path, "read_bytes", hooked_read_bytes):
            binding = runtime_evidence.bind_capture(
                root, capture, static_inputs=static_inputs, phase="PARENT_EVIDENCE",
                source_revision=snapshot["revision"], input_snapshot=snapshot)
        self.assertTrue(swapped)
        self.assertEqual(binding["raw_artifacts"]["python-audit.json"]["sha256"], sha(original))
        self.assertEqual(binding["tests"][node_id]["result"]["outcome"], "PASSED")
        self.assertEqual((capture / "python-audit.json").read_bytes(), changed)

    def test_p23_post_decision_rejects_changed_child_input_same_revision(self):
        root, capture, static_inputs, actual_snapshot, _, _, _ = \
            self._minimal_runtime_evidence_fixture("p23-child-input-bind")
        expected_snapshot = json.loads(json.dumps(actual_snapshot))
        expected_snapshot["tests"][next(iter(static_inputs))]["files"].append(
            {"path": "unused-declared-input.txt", "sha256": "0" * 64, "mode": 0o100644})
        packet_body = {
            "schema": dc.PACKET_SCHEMA,
            "child_revision": actual_snapshot["revision"],
            "child_input_sha256": dc.digest(expected_snapshot),
            "decisions": {},
        }
        packet = {**packet_body, "packet_sha256": dc.digest(packet_body)}
        with self.assertRaisesRegex(ValueError, "child input digest differs from sealed prediction"):
            runtime_evidence.bind_capture(
                root, capture, static_inputs=static_inputs,
                phase="POST_DECISION_VALIDATION", source_revision=actual_snapshot["revision"],
                input_snapshot=actual_snapshot, prediction_packet=packet)

    @staticmethod
    def unisolated_synthetic_capture(root, output, *, pytest_bin="pytest", strace_bin="strace", bwrap_bin="bwrap"):
        """Test adapter for hosts whose kernel disables user namespaces.

        It still invokes pytest collection on the disposable synthetic fixture;
        hosted CI sets CIR01_REQUIRE_COLLECTION_CAPTURE and uses the real
        network-none Docker collector without this adapter.
        """
        output.mkdir(parents=True)
        revision = subprocess.check_output(["git", "-C", str(root), "rev-parse", "HEAD"], text=True).strip()
        plugin = output / "dc001_collect_plugin.py"
        plugin.write_text(builder.collect_profile.PLUGIN, encoding="utf-8")
        collection_path, status_path, trace_path = (output / "collection.json",
                                                    output / "collection-status.json",
                                                    output / "collection.strace")
        env = os.environ.copy()
        env.update({"PYTEST_DISABLE_PLUGIN_AUTOLOAD": "1", "PYTHONDONTWRITEBYTECODE": "1",
                    "PYTHONPATH": str(output) + os.pathsep + str(root), "DC001_COLLECTION_OUT": str(collection_path),
                    "DC001_COLLECTION_STATUS": str(status_path)})
        command = [pytest_bin, "--collect-only", "-q", "-p", "dc001_collect_plugin"]
        completed = subprocess.run(command, cwd=root, env=env, stdout=subprocess.PIPE,
                                   stderr=subprocess.PIPE, timeout=120, check=False)
        (output / "pytest.stdout").write_bytes(completed.stdout)
        (output / "pytest.stderr").write_bytes(completed.stderr)
        trace = b"synthetic-only, unisolated test adapter; not runtime trace evidence"
        trace_path.write_bytes(trace)
        collection = json.loads(collection_path.read_text()) if collection_path.exists() else None
        status = json.loads(status_path.read_text()) if status_path.exists() else None
        ids = collection.get("nodeids") if isinstance(collection, dict) else None
        captured = (completed.returncode == 0 and isinstance(ids, list) and bool(ids)
                    and ids == sorted(set(ids)) and isinstance(status, dict)
                    and status.get("exitstatus") == 0 and status.get("collected") == len(ids))
        report = {"schema": "CIR-01-DC-001/collection-capture-v1", "source_commit": revision,
                  "collection_status": "CAPTURED" if captured else "UNVERIFIABLE",
                  "nodeids": ids if captured else None,
                  "nodeids_sha256": sha((json.dumps(ids, separators=(",", ":")) + "\n").encode()) if captured else None,
                  "profile_file_sha256": {}, "tool_versions": {"python": sys.version.split()[0]},
                  "exit_code": completed.returncode, "duration_seconds": 0,
                  "artifacts": {"trace_sha256": sha(trace), "stdout_sha256": sha(completed.stdout),
                                "stderr_sha256": sha(completed.stderr)},
                  "trace_scope": "synthetic_test_adapter_only", "trace_completeness": "UNVERIFIED",
                  "network_isolation_mode": "unisolated-test-adapter",
                  "network_namespace": None, "network_namespace_isolated": False,
                  "network_interfaces": None, "network_routes": None,
                  "prediction_eligible": False, "blocking_gaps": ["test-only unisolated adapter"]}
        (output / "collection-report.json").write_text(json.dumps(report, sort_keys=True) + "\n")
        return report

    def test_real_collection_wheel_verification_and_unchanged_predictor_integration(self):
        mode = os.environ.get("CIR01_NETWORK_ISOLATION", "bwrap")
        if mode == "docker-network-none":
            image = os.environ.get("CIR01_COLLECTION_IMAGE", "cir01-collection-runtime:ci")
            command = ["docker", "run", "--rm", "--network", "none", "--read-only", "--cap-drop", "ALL",
                       "--security-opt", "no-new-privileges:true", "--tmpfs",
                       "/tmp:rw,noexec,nosuid,nodev,size=16m", "--user",
                       f"{os.getuid()}:{os.getgid()}", image, "python", "-c",
                       "import json,os; print(json.dumps({'netns':os.readlink('/proc/self/ns/net'),"
                       "'ifaces':sorted(os.listdir('/sys/class/net')),'routes':[open(p).read().splitlines()[1:] "
                       "for p in ('/proc/net/route','/proc/net/ipv6_route')]}))"]
        else:
            command = ["bwrap", "--unshare-net", "--ro-bind", "/", "/", "--dev", "/dev",
                       "--proc", "/proc", "--", "python3", "-c",
                       "import json,os; print(json.dumps({'netns':os.readlink('/proc/self/ns/net'),"
                       "'ifaces':sorted(os.listdir('/sys/class/net')),'routes':[open(p).read().splitlines()[1:] "
                       "for p in ('/proc/net/route','/proc/net/ipv6_route')]}))"]
        probe = subprocess.run(command,
                               stdout=subprocess.PIPE, stderr=subprocess.PIPE, check=False)
        strict_ci = os.environ.get("CIR01_REQUIRE_COLLECTION_CAPTURE") == "1"
        if probe.returncode == 0:
            try:
                probe_result = json.loads(probe.stdout.decode("utf-8").splitlines()[-1])
                host_namespace = os.readlink("/proc/self/ns/net")
                route_tables = probe_result["routes"]
                route_safe = (len(route_tables) == 2
                              and all(all((line.split()[0] if index == 0 else line.split()[-1]) == "lo"
                                           for line in entries if line.split())
                                      for index, entries in enumerate(route_tables))
                              and all(isinstance(line, str) and line.split()
                                      for entries in route_tables for line in entries))
                usable = (probe_result["netns"] != host_namespace
                          and set(probe_result["ifaces"]).issubset({"lo"})
                          and route_safe)
            except (KeyError, IndexError, UnicodeDecodeError, json.JSONDecodeError, OSError):
                usable = False
        else:
            usable = False
        if strict_ci:
            self.assertTrue(usable, probe.stderr.decode("utf-8", "replace"))
        capture_patch = (patch.object(builder.collect_profile, "collect", side_effect=self.unisolated_synthetic_capture)
                         if not usable else patch.object(builder.collect_profile, "collect",
                                                         wraps=builder.collect_profile.collect))
        with capture_patch:
            self._assert_collected_input_integration()

    def _assert_collected_input_integration(self):
        parent_root = self.project("parent")
        parent, parent_prov, parent_out = self.build(parent_root)
        self.assertEqual(parent_prov["scope"], "local-synthetic-only")
        self.assertEqual(parent_prov["project_wheel_record_and_materialized_bytes"], "PASS")
        self.assertEqual(parent_prov["trace_completeness"], "UNVERIFIED")
        self.assertIn("network_namespace_isolated", parent_prov["collection"])
        if os.environ.get("CIR01_NETWORK_ISOLATION") == "docker-network-none":
            self.assertTrue(parent_prov["collection"]["network_namespace_isolated"])
            self.assertEqual(parent_prov["collection"]["network_isolation_mode"], "docker-network-none")
            self.assertEqual(parent_prov["collection"]["network_interfaces"], ["lo"])
            self.assertTrue(parent_prov["profile"]["collection_image_id"].startswith("sha256:"))
            self.assertTrue(parent_prov["profile"]["network"]["isolated"])
        self.assertFalse(parent_prov["prediction_eligible"])
        measured = parent_prov["cost_observations"]
        self.assertEqual(measured["schema"], cost_measure.SCHEMA)
        self.assertTrue(measured["measured_categories"])
        self.assertEqual(measured["trace_completeness"], "UNVERIFIABLE")
        self.assertFalse(measured["prediction_eligible"])
        self.assertTrue((parent_out / "cost-observations.json").is_file())
        self.assertTrue(all(row["wall_ns"] > 0 for row in measured["measured_categories"].values()))
        self.assertEqual(len(parent["tests"]), 1)
        test_id = next(iter(parent["tests"]))
        self.assertEqual(test_id, "tests/test_value.py::test_value")
        self.assertEqual(parent_prov["profile"]["config_files"]["uv.lock"],
                         sha((parent_root / "uv.lock").read_bytes()))
        self.assertEqual(parent_prov["dependency_artifacts"]["synthetic-dep"], sha(self.artifact))

        parent_for_decision = self.add_synthetic_parent_receipts(parent)
        irrelevant_root = self.project("irrelevant", irrelevant=99)
        irrelevant, irrelevant_prov, _ = self.build(irrelevant_root)
        if os.environ.get("CIR01_NETWORK_ISOLATION") == "docker-network-none":
            self.assertIsInstance(parent_prov["collection"]["network_namespace"], str)
            self.assertIsInstance(irrelevant_prov["collection"]["network_namespace"], str)
            self.assertNotIn("namespace", parent_prov["profile"]["network"])
            self.assertEqual(parent_prov["profile"]["network"],
                             irrelevant_prov["profile"]["network"])
        unchanged = dc.predict(parent_for_decision, irrelevant)
        self.assertEqual(unchanged["decisions"][test_id]["decision"], "REUSE",
                         {"decisions": unchanged["decisions"], "closures": parent_prov["test_static_closures"]})
        self.assertNotEqual(parent["wheel"]["artifact_sha256"], irrelevant["wheel"]["artifact_sha256"])

        relevant_root = self.project("relevant", value=8)
        relevant, _, _ = self.build(relevant_root)
        changed = dc.predict(parent_for_decision, relevant)
        self.assertEqual(changed["decisions"][test_id]["decision"], "RERUN")
        # The protocol implementation's predictor function remains byte-semantically unchanged.
        current_source = (ROOT / "tools/dc_001.py").read_text(encoding="utf-8")
        def predictor_ast(source):
            module = ast.parse(source)
            return next(ast.dump(node, include_attributes=False) for node in module.body
                        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)) and node.name == "predict")
        self.assertEqual(hashlib.sha256(predictor_ast(current_source).encode()).hexdigest(),
                         ACCEPTED_PREDICT_AST_SHA256,
                         "predict() AST differs from the accepted main baseline")

    @unittest.skipUnless(shutil.which("strace"), "strace unavailable")
    def test_p23_synthetic_runtime_evidence_and_measured_cost_pipeline(self):
        """Seal first; then bind three real synthetic runs without upgrading trace completeness."""
        shared_setup_started = time.monotonic_ns()
        parent_root = self.project("p23-parent", value=7, irrelevant=1)
        child_root = self.project("p23-child", value=7, irrelevant=2)
        shared_setup_seconds = (time.monotonic_ns() - shared_setup_started) / 1_000_000_000
        parent, parent_prov, parent_out = self.build(parent_root)
        child, child_prov, child_out = self.build(child_root)
        test_id = "tests/test_value.py::test_value"
        test_ids = {test_id}
        self.assertEqual(set(parent["tests"]), test_ids)
        self.assertEqual(set(child["tests"]), test_ids)
        self.assertEqual({key: parent[key] for key in dc.GLOBAL_KEYS},
                         {key: child[key] for key in dc.GLOBAL_KEYS})
        self.assertEqual(parent["dependency_artifacts"], child["dependency_artifacts"])
        self.assertEqual(parent["tests"][test_id]["files"], child["tests"][test_id]["files"])
        self.assertNotIn("demo_pkg/unused.py",
                         {item["path"] for item in child["tests"][test_id]["files"]})
        self.assertNotEqual(parent["wheel"]["artifact_sha256"],
                            child["wheel"]["artifact_sha256"])

        # Parent outcomes and trace references come from raw synthetic captures.
        # Those observations do not prove complete coverage, so prediction fails closed.
        measured_runtime = cost_measure.CostRecorder()
        parent_runtime = None
        parent_capture_dirs, parent_captures = [], []
        command = [sys.executable, "-m", "pytest", "-q", "-p", "tools.runtime_trace",
                   "-p", "no:cacheprovider", "tests/test_value.py"]
        with measured_runtime.measure("parent_trace_capture"):
            parent_runtime = self._runtime_project_copy(parent_root, "p23-parent-runtime")
            for index in range(1, dc.VALIDATION_REPETITIONS + 1):
                capture_dir = self.base / f"p23-parent-capture-{index}"
                captured = runtime_trace.capture_synthetic(
                    parent_runtime, capture_dir, command, timeout_seconds=45)
                if captured["capture_status"] != "CAPTURED_SYNTHETIC":
                    if os.environ.get("CIR01_REQUIRE_POSITIVE_TRACE") == "1":
                        self.fail(f"required P2.3 parent trace {index} was not captured: "
                                  + json.dumps(captured, sort_keys=True))
                    self.skipTest("host cannot provide the positive strace control; CI requires it")
                parent_capture_dirs.append(capture_dir)
                parent_captures.append(captured)
        parent_closure = child["tests"][test_id]["files"]
        parent_bindings = []
        with measured_runtime.measure("trace_processing"):
            for index, capture_dir in enumerate(parent_capture_dirs):
                binding = runtime_evidence.bind_capture(
                    parent_runtime, capture_dir,
                    static_inputs={node_id: parent["tests"][node_id]["files"]
                                   for node_id in test_ids}, phase="PARENT_EVIDENCE",
                    source_revision=parent["revision"],
                    input_snapshot=parent)
                parent_bindings.append(binding)
        parent_for_decision = json.loads(json.dumps(parent))
        for node_id in test_ids:
            parent_test = parent_for_decision["tests"][node_id]
            parent_result_runs = [
                {"run": index, "status": binding["tests"][node_id]["result"]["outcome"],
                 "result_sha256": binding["tests"][node_id]["result_record_sha256"]}
                for index, binding in enumerate(parent_bindings, start=1)]
            parent_test.update({"complete": True,
                                "status": parent_result_runs[0]["status"],
                                "node_id": node_id,
                                "result_runs": parent_result_runs,
                                "result_sha256": dc.digest(parent_result_runs)})
        parent_for_decision["evidence"] = {
            "complete": True,
            "sha256": dc.digest({"source_revision": parent["revision"],
                                 "test_ids": sorted(test_ids),
                                 "result_digests": {
                                     node_id: parent_for_decision["tests"][node_id]["result_sha256"]
                                     for node_id in sorted(test_ids)}})}
        observed_trace_tests = {
            node_id: [{"run": index,
                       "binding_sha256": binding["binding_sha256"],
                       "raw_artifacts": binding["raw_artifacts"],
                       "audit_event_indices": binding["tests"][node_id]["audit_event_indices"],
                       "shared_event_indices": binding["shared_event_indices"]}
                      for index, binding in enumerate(parent_bindings, start=1)]
            for node_id in sorted(test_ids)}
        parent_trace_body = {"schema": "CIR-01-P2.3-observed-parent-trace-v1",
                             "source_revision": parent["revision"],
                             "tests": observed_trace_tests,
                             "completeness": "UNVERIFIABLE"}
        parent_for_decision["trace"] = {
            "coverage": "unverifiable",
            "sha256": dc.digest(parent_trace_body),
            "policy_sha256": dc.digest({"tracer_schema": runtime_trace.SCHEMA,
                                         "known_gaps": list(runtime_trace.PERMANENT_GAPS)}),
            "observed_trace_record": parent_trace_body}
        for binding, captured in zip(parent_bindings, parent_captures, strict=True):
            self.assertEqual(binding["trace_completeness"], "UNVERIFIABLE")
            self.assertFalse(binding["prediction_eligible"])
            self.assertTrue(all(binding["tests"][node_id]["result"]["outcome"] == "PASSED"
                                for node_id in test_ids))
            self.assertEqual(binding["raw_os_trace_sha256"], captured["artifacts"]["os_trace_sha256"])
            self.assertTrue(binding["shared_event_indices"],
                            "pre-test import/collection observations should be retained as shared events")
        altered_snapshot = json.loads(json.dumps(parent))
        altered_snapshot["tests"][test_id]["files"][0]["sha256"] = "0" * 64
        with self.assertRaisesRegex(ValueError, "closures differ from the input snapshot"):
            runtime_evidence.bind_capture(
                parent_runtime, parent_capture_dirs[0],
                static_inputs={node_id: parent["tests"][node_id]["files"]
                               for node_id in test_ids}, phase="PARENT_EVIDENCE",
                source_revision=parent["revision"], input_snapshot=altered_snapshot)
        # A trace file changed after capture cannot be rebound under the old
        # runtime report digest.
        parent_capture_dir = parent_capture_dirs[0]
        original_audit = (parent_capture_dir / "python-audit.json").read_bytes()
        (parent_capture_dir / "python-audit.json").write_bytes(original_audit + b" ")
        with self.assertRaisesRegex(ValueError, "raw artifact digest mismatch"):
            runtime_evidence.bind_capture(
                parent_runtime, parent_capture_dir,
                static_inputs={node_id: parent["tests"][node_id]["files"]
                               for node_id in test_ids}, phase="PARENT_EVIDENCE",
                source_revision=parent["revision"], input_snapshot=parent)
        (parent_capture_dir / "python-audit.json").write_bytes(original_audit)
        changed_input = parent_runtime / parent_closure[0]["path"]
        original_input = changed_input.read_bytes()
        changed_input.write_bytes(original_input + b"\n")
        with self.assertRaisesRegex(ValueError, "static input changed"):
            runtime_evidence.bind_capture(
                parent_runtime, parent_capture_dir,
                static_inputs={node_id: parent["tests"][node_id]["files"]
                               for node_id in test_ids}, phase="PARENT_EVIDENCE",
                source_revision=parent["revision"], input_snapshot=parent)
        changed_input.write_bytes(original_input)

        packet_path = self.base / "p23-prediction.json"
        with measured_runtime.measure("closure"):
            packet = dc.predict(parent_for_decision, child)
        self.assertTrue(all(packet["decisions"][node_id]["decision"] == "UNVERIFIABLE"
                            for node_id in test_ids), packet["decisions"])
        self.assertTrue(all("trace coverage is incomplete" in packet["decisions"][node_id]["reason"]
                            for node_id in test_ids), packet["decisions"])
        with measured_runtime.measure("serialization"):
            dc.write_sealed_packet_once(packet_path, packet)
        frozen_packet = packet_path.read_bytes()

        # All six child executions occur only after the immutable decision seal:
        # three full-suite cost baselines and three traced post-decision checks.
        full_suite_seconds = []
        full_test_seconds: dict[str, list[float]] = {node_id: [] for node_id in test_ids}
        full_suite_raw_runs = []
        env = {"PATH": os.environ.get("PATH", ""), "PYTHONPATH": str(child_root),
               "PYTEST_DISABLE_PLUGIN_AUTOLOAD": "1", "PYTHONDONTWRITEBYTECODE": "1"}
        for index in range(1, dc.VALIDATION_REPETITIONS + 1):
            junit_path = self.base / f"p23-full-suite-{index}.xml"
            full_command = [PYTEST_BIN, "-q", "-p", "no:cacheprovider",
                            f"--junitxml={junit_path}", "tests"]
            started = time.monotonic_ns()
            completed = subprocess.run(full_command, cwd=child_root, env=env,
                                       stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                                       check=False)
            full_suite_seconds.append((time.monotonic_ns() - started) / 1_000_000_000)
            self.assertEqual(completed.returncode, 0,
                             completed.stdout.decode("utf-8", "replace")
                             + completed.stderr.decode("utf-8", "replace"))
            suite_xml = ET.parse(junit_path).getroot()
            cases = suite_xml.findall(".//testcase")
            self.assertEqual(len(cases), len(test_ids), "synthetic full-suite result inventory must be exact")
            seen = set()
            for case in cases:
                file_name = Path(case.get("file", "")).as_posix()
                matching_ids = [candidate for candidate in test_ids
                                if candidate.endswith(f"::{case.get('name')}")]
                self.assertEqual(len(matching_ids), 1,
                                 "JUnit test case name must map to exactly one collected node ID")
                node_id = matching_ids[0]
                if file_name != ".":
                    self.assertTrue(node_id.startswith(file_name + "::"))
                self.assertNotIn(node_id, seen)
                seen.add(node_id)
                self.assertIsNone(case.find("failure"), f"full-suite failure in {node_id}")
                self.assertIsNone(case.find("error"), f"full-suite error in {node_id}")
                self.assertIsNone(case.find("skipped"), f"full-suite skip in {node_id}")
                full_test_seconds[node_id].append(float(case.get("time", "nan")))
            self.assertEqual(seen, test_ids)
            full_suite_raw_runs.append({
                "run": index,
                "elapsed_wall_seconds": full_suite_seconds[-1],
                "returncode": completed.returncode,
                "test_count": len(cases),
                "per_test_status": {node_id: "PASSED" for node_id in sorted(test_ids)},
                "per_test_seconds": {node_id: full_test_seconds[node_id][-1]
                                     for node_id in sorted(test_ids)},
                "junit_path": junit_path,
                "stdout": completed.stdout,
                "stderr": completed.stderr,
            })

        validation_wall_started = time.monotonic_ns()
        runtime_child = self._runtime_project_copy(child_root, "p23-child-runtime")
        child_capture_dirs, child_bindings = [], []
        for run_number in range(1, dc.VALIDATION_REPETITIONS + 1):
            capture_dir = self.base / f"p23-child-capture-{run_number}"
            captured = runtime_trace.capture_synthetic(
                runtime_child, capture_dir, command, timeout_seconds=45)
            if captured["capture_status"] != "CAPTURED_SYNTHETIC":
                if os.environ.get("CIR01_REQUIRE_POSITIVE_TRACE") == "1":
                    self.fail(f"required P2.3 child trace {run_number} is not captured: "
                              + json.dumps(captured, sort_keys=True))
                self.skipTest("host cannot provide all positive strace controls; CI requires them")
            binding = runtime_evidence.bind_capture(
                runtime_child, capture_dir,
                static_inputs={node_id: child["tests"][node_id]["files"] for node_id in test_ids},
                phase="POST_DECISION_VALIDATION", source_revision=child["revision"],
                input_snapshot=child, prediction_packet=packet)
            child_capture_dirs.append(capture_dir)
            child_bindings.append(binding)
            self.assertTrue(all(binding["tests"][node_id]["result"]["outcome"] == "PASSED"
                                for node_id in test_ids))
            self.assertEqual(binding["prediction_packet_sha256"], packet["packet_sha256"])
            self.assertEqual(binding["trace_completeness"], "UNVERIFIABLE")
            self.assertFalse(binding["prediction_eligible"])

        self.assertEqual(packet_path.read_bytes(), frozen_packet)
        validation = {
            "schema": dc.VALIDATION_SCHEMA, "child_revision": child["revision"],
            "tests": {node_id: {
                "trace_runs": [{"run": index, "trace_coverage": "unverifiable", "inputs": {}}
                               for index in range(1, dc.VALIDATION_REPETITIONS + 1)],
                "result_runs": [{"run": index,
                                 "status": binding["tests"][node_id]["result"]["outcome"],
                                 "result_sha256": binding["tests"][node_id]["result_record_sha256"]}
                                          for index, binding in enumerate(child_bindings, start=1)]}
                      for node_id in sorted(test_ids)}}
        verdicts = dc.validate_prediction(packet, validation)
        self.assertEqual(verdicts["verdicts"], {},
                         "the validator must not evaluate reuse when the sealed prediction is UNVERIFIABLE")
        outcome_comparison = {}
        for node_id in test_ids:
            parent_outcomes = [binding["tests"][node_id]["result"]["outcome"]
                               for binding in parent_bindings]
            child_outcomes = [binding["tests"][node_id]["result"]["outcome"]
                              for binding in child_bindings]
            outcome_comparison[node_id] = {
                "parent_stable": len(set(parent_outcomes)) == 1,
                "child_stable": len(set(child_outcomes)) == 1,
                "observed_outcomes_agree": (len(set(parent_outcomes)) == 1
                                             and len(set(child_outcomes)) == 1
                                             and parent_outcomes[0] == child_outcomes[0]),
                "evaluates_prediction": False,
            }
        post_validation_trace_bindings = {
            node_id: [{"run": index,
                       "binding_sha256": binding["binding_sha256"],
                       "raw_artifacts": binding["raw_artifacts"],
                       "audit_event_indices": binding["tests"][node_id]["audit_event_indices"],
                       "shared_event_indices": binding["shared_event_indices"],
                       "trace_completeness": "UNVERIFIABLE"}
                      for index, binding in enumerate(child_bindings, start=1)]
            for node_id in sorted(test_ids)}
        validation_seconds = (time.monotonic_ns() - validation_wall_started) / 1_000_000_000

        reused_seconds: dict[str, float] = {}
        merged_cost = cost_measure.merge_reports(
            parent_prov["cost_observations"], child_prov["cost_observations"],
            measured_runtime.report(), require_all=True)
        edge = f"{packet['parent_revision']}..{packet['child_revision']}"
        row = cost_measure.cost_row(
            merged_cost, edge=edge, prediction=packet,
            shared_setup_allocated_seconds=shared_setup_seconds,
            full_suite_seconds=statistics.median(full_suite_seconds),
            validation_seconds=validation_seconds,
            reused_test_seconds=reused_seconds)
        summary = dc.summarize_cost([row], {edge: packet})
        self.assertEqual(summary["edges"], 1)
        self.assertEqual(summary["edge_denominator"], 1)
        self.assertEqual(summary["validation_cost_seconds"], validation_seconds)

        output = os.environ.get("CIR01_P23_EVIDENCE_OUT")
        if output:
            worktree_status = subprocess.check_output(
                ["git", "-C", str(ROOT), "status", "--porcelain", "--untracked-files=all"],
                text=True)
            if worktree_status:
                self.fail("P2.3 evidence bundle requires the exact clean checked-out implementation revision")
            evidence_out = Path(output)
            if evidence_out.exists():
                allowed = {"runtime-attribution-control"}
                if {path.name for path in evidence_out.iterdir()} - allowed:
                    self.fail("P2.3 evidence output path contains unexpected files")
            else:
                evidence_out.mkdir(parents=True)
            shutil.copytree(parent_out, evidence_out / "parent-input-build")
            shutil.copytree(child_out, evidence_out / "child-input-build")
            for index, capture_dir in enumerate(parent_capture_dirs, start=1):
                shutil.copytree(capture_dir, evidence_out / f"parent-runtime-capture-{index}")
            for index, capture_dir in enumerate(child_capture_dirs, start=1):
                shutil.copytree(capture_dir, evidence_out / f"child-runtime-validation-{index}")
            for run in full_suite_raw_runs:
                run_dir = evidence_out / f"full-suite-baseline-{run['run']}"
                run_dir.mkdir()
                shutil.copyfile(run["junit_path"], run_dir / "junit.xml")
                (run_dir / "stdout").write_bytes(run["stdout"])
                (run_dir / "stderr").write_bytes(run["stderr"])
            for index, binding in enumerate(parent_bindings, start=1):
                (evidence_out / f"parent-runtime-binding-{index}.json").write_bytes(
                    dc.canonical_bytes(binding) + b"\n")
            for index, binding in enumerate(child_bindings, start=1):
                (evidence_out / f"child-runtime-binding-{index}.json").write_bytes(
                    dc.canonical_bytes(binding) + b"\n")
            parent_decision_path = evidence_out / "parent-decision-input.json"
            parent_decision_path.write_bytes(dc.canonical_bytes(parent_for_decision) + b"\n")
            dc.write_sealed_packet_once(evidence_out / "prediction-packet.json", packet)
            # Independently re-derive the exact decision-input digest and the
            # evidence links from the preserved package before indexing it.
            archived_parent = dc.load_json(parent_decision_path)
            archived_packet = dc.load_json(evidence_out / "prediction-packet.json")
            self.assertEqual(dc.digest(archived_parent), archived_packet["parent_input_sha256"])
            archived_evidence_digest = dc.digest({
                "source_revision": archived_parent["revision"],
                "test_ids": sorted(archived_parent["tests"]),
                "result_digests": {
                    node_id: archived_parent["tests"][node_id]["result_sha256"]
                    for node_id in sorted(archived_parent["tests"])}})
            self.assertEqual(archived_parent["evidence"]["sha256"], archived_evidence_digest)
            archived_trace = archived_parent["trace"]["observed_trace_record"]
            self.assertEqual(archived_parent["trace"]["sha256"], dc.digest(archived_trace))
            for index in range(1, dc.VALIDATION_REPETITIONS + 1):
                binding_path = evidence_out / f"parent-runtime-binding-{index}.json"
                archived_binding = dc.load_json(binding_path)
                binding_body = {key: value for key, value in archived_binding.items()
                                if key != "binding_sha256"}
                self.assertEqual(archived_binding["binding_sha256"], dc.digest(binding_body))
                for node_id in sorted(archived_parent["tests"]):
                    trace_run = archived_trace["tests"][node_id][index - 1]
                    self.assertEqual(trace_run["binding_sha256"], archived_binding["binding_sha256"])
                    self.assertEqual(trace_run["raw_artifacts"], archived_binding["raw_artifacts"])
                capture_path = evidence_out / f"parent-runtime-capture-{index}"
                for item in archived_binding["raw_artifacts"].values():
                    raw_path = capture_path / item["path"]
                    self.assertEqual(sha(raw_path.read_bytes()), item["sha256"])
            cost_measure.CostRecorder.write(evidence_out / "cost-observations.json", merged_cost)
            parent_source_tar = subprocess.check_output(
                ["git", "-C", str(parent_root), "archive", "--format=tar", parent["revision"]])
            child_source_tar = subprocess.check_output(
                ["git", "-C", str(child_root), "archive", "--format=tar", child["revision"]])
            (evidence_out / "parent-source.tar").write_bytes(parent_source_tar)
            (evidence_out / "child-source.tar").write_bytes(child_source_tar)
            implementation_revision = subprocess.check_output(
                ["git", "-C", str(ROOT), "rev-parse", "HEAD"], text=True).strip()
            implementation_source_tar = subprocess.check_output(
                ["git", "-C", str(ROOT), "archive", "--format=tar", implementation_revision])
            (evidence_out / "implementation-source.tar").write_bytes(implementation_source_tar)
            implementation_files = {}
            for relative in P23_IMPLEMENTATION_FILES:
                path = ROOT / relative
                if path.is_symlink() or not path.is_file():
                    self.fail(f"missing or unsafe implementation source file: {relative}")
                file_bytes = path.read_bytes()
                implementation_files[relative] = {
                    "sha256": sha(file_bytes), "bytes": len(file_bytes)}
            implementation_manifest = {
                "schema": "CIR-01-P2.3-implementation-file-manifest-v1",
                "implementation_revision": implementation_revision,
                "files": implementation_files,
            }
            (evidence_out / "implementation-file-manifest.json").write_bytes(
                dc.canonical_bytes(implementation_manifest) + b"\n")
            pytest_version = subprocess.check_output(
                [PYTEST_BIN, "--version"], text=True, stderr=subprocess.STDOUT).strip()
            (evidence_out / "measurement-profile.json").write_bytes(dc.canonical_bytes({
                "scope": "synthetic-only",
                "python_version": sys.version,
                "python_implementation": platform.python_implementation(),
                "host_platform": platform.platform(),
                "host_machine": platform.machine(),
                "pytest_executable": Path(PYTEST_BIN).name,
                "pytest_version": pytest_version,
                "strace_version": parent_captures[0]["strace_version"],
                "collection_network_mode": parent_prov["profile"]["network"]["mode"],
                "collection_image_id": parent_prov["profile"]["collection_image_id"],
                "implementation_revision": implementation_revision,
                "tracer_schema": runtime_trace.SCHEMA,
                "deterministic_command": [
                    "python", "-m", "unittest", "-v",
                    "tests.test_build_inputs.CollectedInputBuilderTests.test_p23_runtime_binds_per_test_and_shared_events_without_completeness_claim",
                    "tests.test_build_inputs.CollectedInputBuilderTests.test_p23_synthetic_runtime_evidence_and_measured_cost_pipeline"],
            }) + b"\n")
            (evidence_out / "cost-ledger.json").write_bytes(
                dc.canonical_bytes({"schema": "CIR-01-EXP-001/synthetic-cost-ledger-v1",
                                    "row": row, "summary": summary,
                                    "full_suite_repetitions": [
                                        {key: value for key, value in run.items()
                                         if key not in {"junit_path", "stdout", "stderr"}}
                                        for run in full_suite_raw_runs],
                                    "shared_setup_observation": {
                                        "measured_wall_seconds": shared_setup_seconds,
                                        "allocation_rule": "one synthetic registered edge; full amount allocated to this edge"},
                                    "raw_outcome_comparison_not_prediction_validation": outcome_comparison,
                                    "utility_claim": "NOT_ESTABLISHED; trace completeness UNVERIFIABLE"}) + b"\n")
            (evidence_out / "post-validation.json").write_bytes(
                dc.canonical_bytes({"validation": validation, "dc_validator_output": verdicts,
                                    "observed_outcome_comparison": outcome_comparison,
                                    "raw_trace_binding_refs": post_validation_trace_bindings,
                                    "prediction_packet_sha256": packet["packet_sha256"],
                                    "trace_completeness": "UNVERIFIABLE"}) + b"\n")
            files = {}
            for path in sorted(evidence_out.rglob("*"), key=lambda item: item.as_posix().encode("utf-8")):
                if path.is_file() and path.name != "evidence-index.json":
                    relative = path.relative_to(evidence_out).as_posix()
                    files[relative] = {"sha256": sha(path.read_bytes()), "bytes": path.stat().st_size}
            (evidence_out / "evidence-index.json").write_bytes(
                dc.canonical_bytes({"schema": "CIR-01-P2.3-synthetic-evidence-index-v1",
                                    "scope": "synthetic-only",
                                    "parent_revision": parent["revision"],
                                    "child_revision": child["revision"],
                                    "implementation_revision": implementation_revision,
                                    "parent_source_tar_sha256": sha(parent_source_tar),
                                    "child_source_tar_sha256": sha(child_source_tar),
                                    "implementation_source_tar_sha256": sha(implementation_source_tar),
                                    "implementation_file_manifest_sha256": sha(
                                        (evidence_out / "implementation-file-manifest.json").read_bytes()),
                                    "prediction_packet_sha256": packet["packet_sha256"],
                                    "trace_completeness": "UNVERIFIABLE",
                                    "files": files}) + b"\n")

    @unittest.skipUnless(shutil.which("strace"), "strace unavailable")
    def test_p23_runtime_binds_per_test_and_shared_events_without_completeness_claim(self):
        root = self.project("p23-attribution", independent_test=True, runtime_fixture=True)
        revision = subprocess.check_output(["git", "-C", str(root), "rev-parse", "HEAD"],
                                           text=True).strip()
        test_paths = ("tests/test_value.py", "tests/test_unrelated.py")
        static_inputs = {
            f"{test_path}::{test_path.rsplit('/', 1)[-1][:-3]}":
                dc.static_closure(root, test_path)["files"]
            for test_path in test_paths}
        snapshot = {"schema": dc.SCHEMA, "revision": revision,
                    "tests": {node_id: {"files": files} for node_id, files in static_inputs.items()}}
        runtime_root = self._runtime_project_copy(root, "p23-attribution-runtime")
        test_ids = sorted(static_inputs)
        command = [sys.executable, "-m", "pytest", "-q", "-p", "tools.runtime_trace",
                   "-p", "no:cacheprovider", "tests"]
        capture_dir = self.base / "p23-attribution-capture"
        captured = runtime_trace.capture_synthetic(runtime_root, capture_dir, command,
                                                   timeout_seconds=45)
        if captured["capture_status"] != "CAPTURED_SYNTHETIC":
            if os.environ.get("CIR01_REQUIRE_POSITIVE_TRACE") == "1":
                self.fail(f"required P2.3 attribution trace was not captured: "
                          + json.dumps(captured, sort_keys=True))
            self.skipTest("host cannot provide positive trace; CI requires it")
        binding = runtime_evidence.bind_capture(
            runtime_root, capture_dir, static_inputs=static_inputs, phase="PARENT_EVIDENCE",
            source_revision=revision, input_snapshot=snapshot)
        self.assertEqual(set(binding["tests"]), set(test_ids))
        self.assertTrue(binding["shared_event_indices"])
        self.assertEqual(binding["trace_completeness"], "UNVERIFIABLE")
        self.assertFalse(binding["prediction_eligible"])
        for node_id in test_ids:
            test_binding = binding["tests"][node_id]
            self.assertTrue(test_binding["audit_event_indices"],
                            f"runtime fixture event missing attribution to {node_id}")
            self.assertTrue(any(event["path"] == "pytest.ini"
                                for event in test_binding["observed_project_paths"]))
        output = os.environ.get("CIR01_P23_EVIDENCE_OUT")
        if output:
            attribution_out = Path(output) / "runtime-attribution-control"
            if attribution_out.exists():
                self.fail("P2.3 attribution evidence output already exists")
            attribution_out.mkdir(parents=True, exist_ok=False)
            shutil.copytree(capture_dir, attribution_out / "capture")
            (attribution_out / "binding.json").write_bytes(dc.canonical_bytes(binding) + b"\n")
            index_path = Path(output) / "evidence-index.json"
            if index_path.is_file():
                index = json.loads(index_path.read_text(encoding="utf-8"))
                index["files"] = {
                    path.relative_to(Path(output)).as_posix(): {
                        "sha256": sha(path.read_bytes()), "bytes": path.stat().st_size}
                    for path in sorted(Path(output).rglob("*"),
                                       key=lambda item: item.as_posix().encode("utf-8"))
                    if path.is_file() and path != index_path}
                index_path.write_bytes(dc.canonical_bytes(index) + b"\n")

    def _runtime_project_copy(self, source: Path, name: str) -> Path:
        target = self.base / name
        target.mkdir()
        tracked = subprocess.check_output(["git", "-C", str(source), "ls-files", "-z"]).split(b"\0")
        for raw in tracked:
            if not raw:
                continue
            relative = raw.decode("utf-8")
            source_path = source / relative
            target_path = target / relative
            target_path.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(source_path, target_path)
        (target / runtime_trace.SYNTHETIC_MARKER).write_text(
            runtime_trace.SYNTHETIC_MARKER_CONTENT, encoding="utf-8")
        return target

    def test_wheel_record_detects_byte_mutation_and_duplicate_members(self):
        root = self.project("wheel")
        project, _ = builder._project(root)
        files, _ = builder._source_files(root, project)
        wheel = builder._wheel_bytes(project["name"], project["version"], files)
        filename = "synthetic_app-1.0.0-py3-none-any.whl"
        _, _, members = builder._verify_wheel(wheel, filename)
        self.assertEqual(len(members), len(set(members)))
        changed = bytearray(wheel)
        changed[0] ^= 0x01
        with self.assertRaises(ValueError):
            builder._verify_wheel(bytes(changed), filename)

        # Re-seal the wheel's RECORD after changing its declared compatibility
        # tag. Byte integrity alone must not make an unsupported tag acceptable.
        changed_members = dict(members)
        dist = next(path.split("/", 1)[0] for path in changed_members
                    if path.endswith(".dist-info/RECORD"))
        changed_members[f"{dist}/WHEEL"] = (
            "Wheel-Version: 1.0\nGenerator: synthetic-test\n"
            "Root-Is-Purelib: true\nTag: cp313-cp313-manylinux_2_28_x86_64\n"
        ).encode()
        changed_members[f"{dist}/RECORD"] = builder._wheel_record(
            {path: data for path, data in changed_members.items()
             if path != f"{dist}/RECORD"}, f"{dist}/RECORD")
        retagged = builder._wheel_bytes("synthetic-app", "1.0.0", {
            "demo_pkg/x.py": b"X=1\n"})
        with zipfile.ZipFile(io.BytesIO(retagged), "r") as archive:
            retagged_members = {item.filename: archive.read(item) for item in archive.infolist()}
        retagged_members[f"{dist}/WHEEL"] = changed_members[f"{dist}/WHEEL"]
        retagged_members[f"{dist}/RECORD"] = builder._wheel_record(
            {path: data for path, data in retagged_members.items()
             if path != f"{dist}/RECORD"}, f"{dist}/RECORD")
        retagged_bytes = io.BytesIO()
        with zipfile.ZipFile(retagged_bytes, "w", compression=zipfile.ZIP_STORED) as archive:
            for path, data in retagged_members.items():
                archive.writestr(path, data)
        with self.assertRaisesRegex(ValueError, "unsupported wheel tags"):
            builder._verify_wheel(retagged_bytes.getvalue(), filename)

    def test_dangling_optional_profile_symlink_fails_closed(self):
        root = self.project("dangling-config", with_dep=False)
        (root / "pytest.ini").symlink_to(root / "missing-pytest.ini")
        run(["git", "-C", str(root), "add", "pytest.ini"])
        run(["git", "-C", str(root), "commit", "-qm", "tracked dangling config symlink"])
        with self.assertRaisesRegex(ValueError, "missing or unsafe required file: pytest.ini"):
            builder.build_input(root, self.base / "dangling-config-out", pytest_bin=PYTEST_BIN)

    def test_missing_dependency_artifact_and_uv_lock_conflict_fail_closed(self):
        root = self.project("bad-lock")
        artifact = root / "dependency-artifacts" / self.artifact_name
        artifact.write_bytes(self.artifact + b"tamper")
        project, _ = builder._project(root)
        with self.assertRaisesRegex(ValueError, "worktree bytes differ from pinned Git blob"):
            builder._dependency_inputs(root, project, root)

        conflict = self.project("uv-conflict", uv_digest_mismatch=True)
        conflict_project, _ = builder._project(conflict)
        with self.assertRaisesRegex(ValueError, "conflicts with uv.lock"):
            builder._dependency_inputs(conflict, conflict_project, conflict)

        missing = self.project("missing-artifact")
        (missing / "dependency-artifacts" / self.artifact_name).unlink()
        missing_project, _ = builder._project(missing)
        with self.assertRaisesRegex(ValueError, "artifact missing or unsafe"):
            builder._dependency_inputs(missing, missing_project, missing)

        bad_build = self.project("bad-build-lock", build_digest_mismatch=True)
        bad_build_project, _ = builder._project(bad_build)
        with self.assertRaisesRegex(ValueError, "does not bind this exact offline synthetic builder"):
            builder._dependency_inputs(bad_build, bad_build_project, bad_build)

    def test_missing_or_unverifiable_collection_never_emits_decision_input(self):
        root = self.project("bad-collection", with_dep=False)
        out = self.base / "bad-collection-out"
        failed = {"collection_status": "UNVERIFIABLE", "source_commit":
                  subprocess.check_output(["git", "-C", str(root), "rev-parse", "HEAD"], text=True).strip()}
        with patch.object(builder.collect_profile, "collect", return_value=failed):
            with self.assertRaisesRegex(ValueError, "pytest collection was incomplete"):
                builder.build_input(root, out)
        self.assertFalse((out / "decision-input.json").exists())

    def test_source_change_after_collection_is_rejected(self):
        root = self.project("source-race", with_dep=False)
        out = self.base / "source-race-out"
        def capture_then_change(project_root, output, **kwargs):
            result = self.unisolated_synthetic_capture(project_root, output, **kwargs)
            (project_root / "demo_pkg/value.py").write_text("def value(): return 123\n", encoding="utf-8")
            return result
        with patch.object(builder.collect_profile, "collect", side_effect=capture_then_change):
            with self.assertRaisesRegex(ValueError, "checkout changed during input construction"):
                builder.build_input(root, out, pytest_bin=PYTEST_BIN)
        self.assertFalse((out / "decision-input.json").exists())

    def test_duplicate_wheel_member_is_rejected(self):
        name, version = "synthetic-app", "1.0.0"
        raw = builder._wheel_bytes(name, version, {"demo_pkg/x.py": b"X=1\n"})
        # A ZIP with duplicate central-directory names is rejected before RECORD use.
        import io, zipfile
        stream = io.BytesIO()
        with zipfile.ZipFile(io.BytesIO(raw)) as source, zipfile.ZipFile(stream, "w") as target:
            for entry in source.infolist():
                target.writestr(entry, source.read(entry))
            target.writestr("demo_pkg/x.py", b"X=2\n")
        with self.assertRaisesRegex(ValueError, "duplicate members"):
            builder._verify_wheel(stream.getvalue(), "synthetic_app-1.0.0-py3-none-any.whl")

    def test_collector_duplicate_or_inconsistent_inventory_fails_closed(self):
        root = self.project("bad-inventory", with_dep=False)
        revision = subprocess.check_output(["git", "-C", str(root), "rev-parse", "HEAD"], text=True).strip()
        fake = {"schema": "CIR-01-DC-001/collection-capture-v1", "source_commit": revision,
                "collection_status": "CAPTURED", "nodeids": ["tests/test_value.py::x"] * 2,
                "nodeids_sha256": "0" * 64, "artifacts": {"trace_sha256": "1" * 64}}
        out = self.base / "bad-inventory-out"
        with patch.object(builder.collect_profile, "collect", return_value=fake):
            with self.assertRaisesRegex(ValueError, "test inventory is missing, duplicate, or inconsistent"):
                builder.build_input(root, out)
        self.assertFalse((out / "decision-input.json").exists())


if __name__ == "__main__":
    unittest.main()
