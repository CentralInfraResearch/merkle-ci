"""Synthetic static-closure evidence through DC-001 prediction.

The closed-world trace object here is a test oracle for the tiny fixture, not
output from the OS tracer and not evidence that production traces are complete.
"""
import hashlib
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
import dc_001 as dc


def _sha(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def _make_snapshot(root: Path, revision: str, *, prior_result: str | None = None):
    test_id = "tests/test_value.py::test_value"
    closure = dc.static_closure(root, "tests/test_value.py")
    if not closure["supported"]:
        raise AssertionError(f"fixture left supported subset: {closure['unsupported']}")

    # Independently re-read every file named by static_closure and verify the
    # raw-byte digest and file mode before using the closure as decision input.
    for entry in closure["files"]:
        path = root / entry["path"]
        data = path.read_bytes()
        mode = 0o100755 if path.stat().st_mode & 0o111 else 0o100644
        if _sha(data) != entry["sha256"] or mode != entry["mode"]:
            raise AssertionError(f"source closure does not match fixture bytes: {entry['path']}")

    members = []
    package_members = []
    for source_path, wheel_path in (
        ("src/demo/__init__.py", "demo/__init__.py"),
        ("src/demo/logic.py", "demo/logic.py"),
    ):
        data = (root / source_path).read_bytes()
        package_members.append(wheel_path)
        members.append({
            "path": wheel_path,
            "wheel_member_sha256": _sha(data),
            "installed_sha256": _sha(data),
            "source_path": source_path,
            "source_sha256": _sha(data),
        })
    wheel = {
        "artifact_sha256": _sha(b"synthetic-wheel\0" + b"".join(
            (root / item["source_path"]).read_bytes() for item in members)),
        "inventory_complete": True,
        "members": members,
    }
    wheel["manifest_sha256"] = dc.digest(wheel)

    test = {
        "test_id": test_id,
        "supported": True,
        "files": closure["files"],
        "package_members": package_members,
        "pre_inputs": {},
    }
    if prior_result is not None:
        test.update({
            "complete": True,
            "status": "PASSED",
            "node_id": test_id,
            "result_sha256": prior_result,
        })

    # This fixture has no dynamic inputs by construction. The declared
    # closed-world receipt is test-oracle evidence; it is deliberately not
    # presented as a captured or authenticated runtime trace.
    trace_receipt = {
        "schema": "CIR-01-synthetic-closed-world-trace/v1",
        "scope": "fixture-only; no dynamic input operations",
        "test_id": test_id,
        "source_closure_sha256": dc.digest(closure["files"]),
        "dynamic_inputs": [],
    }
    trace_sha = _sha(dc.canonical_bytes(trace_receipt))
    policy_sha = _sha(b"CIR-01 synthetic closed-world fixture policy v1")
    snapshot = {
        "schema": dc.SCHEMA,
        "revision": revision,
        "suite_sha256": _sha(b"single synthetic test"),
        "profile_sha256": _sha(b"pinned CI Python and pytest profile"),
        "uv_lock_sha256": _sha(b"synthetic runtime lock"),
        "build_lock_sha256": _sha(b"synthetic build lock"),
        "dependency_artifacts": {"synthetic-runtime": _sha(b"pinned synthetic runtime")},
        "wheel": wheel,
        "tests": {test_id: test},
    }
    if prior_result is not None:
        evidence_receipt = {
            "schema": "CIR-01-synthetic-parent-evidence/v1",
            "revision": revision,
            "test_id": test_id,
            "source_closure_sha256": dc.digest(closure["files"]),
            "wheel_manifest_sha256": wheel["manifest_sha256"],
            "trace_sha256": trace_sha,
            "prior_result_sha256": prior_result,
        }
        snapshot["evidence"] = {
            "complete": True,
            "sha256": _sha(dc.canonical_bytes(evidence_receipt)),
        }
        snapshot["trace"] = {
            "coverage": "complete",
            "sha256": trace_sha,
            "policy_sha256": policy_sha,
            "tests": {test_id: {}},
        }
    return snapshot, closure


class VerifiedSyntheticReuseIntegrationTests(unittest.TestCase):
    def test_verified_static_closure_reuses_then_changed_dependency_reruns(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            (root / "src/demo").mkdir(parents=True)
            (root / "tests").mkdir()
            (root / "src/demo/__init__.py").write_text("", encoding="utf-8")
            (root / "src/demo/logic.py").write_text(
                "def value():\n    return 7\n", encoding="utf-8")
            (root / "tests/test_value.py").write_text(
                "from demo.logic import value\n"
                "def test_value():\n    assert value() == 7\n",
                encoding="utf-8")

            env = os.environ.copy()
            env["PYTEST_DISABLE_PLUGIN_AUTOLOAD"] = "1"
            env["PYTHONPATH"] = str(root / "src")
            command = [sys.executable, "-m", "pytest", "-q", "-p", "no:cacheprovider"]
            parent_run = subprocess.run(
                command, cwd=root, env=env, text=True, capture_output=True, check=False)
            self.assertEqual(parent_run.returncode, 0, parent_run.stdout + parent_run.stderr)
            parent_result_sha = _sha((parent_run.stdout + parent_run.stderr).encode("utf-8"))

            parent, parent_closure = _make_snapshot(
                root, "1" * 40, prior_result=parent_result_sha)
            child_same, child_closure = _make_snapshot(root, "2" * 40)
            self.assertEqual(parent_closure["files"], child_closure["files"])
            prediction = dc.predict(parent, child_same)
            self.assertEqual(prediction["decisions"]["tests/test_value.py::test_value"]["decision"],
                             "REUSE")

            # Change a dependency actually discovered and byte-verified by the
            # static collector. The child test now fails, but prediction is made
            # before that run and correctly requires RERUN.
            (root / "src/demo/logic.py").write_text(
                "def value():\n    return 8\n", encoding="utf-8")
            child_changed, changed_closure = _make_snapshot(root, "3" * 40)
            self.assertNotEqual(parent_closure["files"], changed_closure["files"])
            changed_prediction = dc.predict(parent, child_changed)
            self.assertEqual(
                changed_prediction["decisions"]["tests/test_value.py::test_value"]["decision"],
                "RERUN")
            self.assertEqual(
                changed_prediction["decisions"]["tests/test_value.py::test_value"]["reason"],
                "fingerprint changed")

            child_run = subprocess.run(
                command, cwd=root, env=env, text=True, capture_output=True, check=False)
            self.assertNotEqual(child_run.returncode, 0, child_run.stdout + child_run.stderr)


if __name__ == "__main__":
    unittest.main()
