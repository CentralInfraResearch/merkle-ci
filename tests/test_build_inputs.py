"""Synthetic end-to-end controls for evidence-derived DC-001 inputs."""
from __future__ import annotations

import ast
import hashlib
import io
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest
import zipfile
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from tools import build_inputs as builder
from tools import dc_001 as dc

PYTEST_BIN = os.environ.get("CIR01_TEST_PYTEST", "pytest")
ACCEPTED_PREDICT_AST_SHA256 = "424078b83d742ba8be08bfa4abf86cd41f19ad2e42153084123b10c2ad03da3f"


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
                independent_test=False):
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
