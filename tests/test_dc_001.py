"""Synthetic conformance controls for the pre-child DC-001 decision engine."""
import copy
import hashlib
import inspect
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
import dc_001 as dc


def sha(text):
    return hashlib.sha256(text.encode()).hexdigest()


def wheel(artifact, members):
    value = {"artifact_sha256": sha(artifact), "inventory_complete": True,
             "members": members}
    value["manifest_sha256"] = dc.digest(value)
    return value


def member(path, source, source_bytes, member_bytes=None):
    installed = member_bytes if member_bytes is not None else source_bytes
    return {"path": path, "wheel_member_sha256": sha(installed),
            "installed_sha256": sha(installed), "source_path": source,
            "source_sha256": sha(source_bytes)}


def test_record(test_id, source_path, source_bytes, package_ref, status="PASSED"):
    return {"test_id": test_id, "supported": True,
            "files": [{"path": source_path, "mode": 0o100644,
                       "sha256": sha(source_bytes)}],
            "package_members": [package_ref], "pre_inputs": {},
            "complete": True, "status": status, "node_id": test_id,
            "result_sha256": sha(test_id + status)}


def child_record(test_id, source_path, source_bytes, package_ref):
    return {"test_id": test_id, "supported": True,
            "files": [{"path": source_path, "mode": 0o100644,
                       "sha256": sha(source_bytes)}],
            "package_members": [package_ref], "pre_inputs": {}}


def inputs():
    pmod, qmod = "module-p-v1", "module-q-v1"
    p_member = member("pkg/p.py", "src/p.py", pmod)
    q_member = member("pkg/q.py", "src/q.py", qmod)
    parent_wheel = wheel("parent-wheel", [p_member, q_member])
    child_wheel = wheel("child-wheel", [p_member, q_member])
    parent = {"schema": dc.SCHEMA, "revision": "1" * 40,
              "suite_sha256": sha("suite"), "profile_sha256": sha("profile"),
              "uv_lock_sha256": sha("uv-lock"), "build_lock_sha256": sha("build-lock"),
              "dependency_artifacts": {"dep-a": sha("dep-a")},
              "wheel": parent_wheel,
              "evidence": {"complete": True, "sha256": sha("parent-evidence")},
              "trace": {"coverage": "complete", "sha256": sha("trace"),
                        "policy_sha256": sha("trace-policy"),
                        "tests": {"test_p": {}, "test_q": {}}},
              "tests": {"test_p": test_record("test_p", "src/p.py", pmod, "pkg/p.py"),
                        "test_q": test_record("test_q", "src/q.py", qmod, "pkg/q.py")}}
    child = {"schema": dc.SCHEMA, "revision": "2" * 40,
             "suite_sha256": sha("suite"), "profile_sha256": sha("profile"),
             "uv_lock_sha256": sha("uv-lock"), "build_lock_sha256": sha("build-lock"),
             "dependency_artifacts": {"dep-a": sha("dep-a")},
             "wheel": child_wheel,
             "tests": {"test_p": child_record("test_p", "src/p.py", pmod, "pkg/p.py"),
                       "test_q": child_record("test_q", "src/q.py", qmod, "pkg/q.py")}}
    return parent, child


class PredictiveClosureTests(unittest.TestCase):
    def test_static_resolver_follows_local_imports_and_shared_conftest(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            for path, text in {
                "pyproject.toml": "[tool.pytest.ini_options]\n",
                "pkg/__init__.py": "",
                "pkg/a.py": "from pkg import helper\n",
                "pkg/helper.py": "VALUE = 1\n",
                "pkg/b.py": "VALUE = 2\n",
                "tests/test_a.py": "from pkg import a\ndef test_a(): pass\n",
                "tests/conftest.py": "import pkg.helper\n",
            }.items():
                dest = root / path
                dest.parent.mkdir(parents=True, exist_ok=True)
                dest.write_text(text)
            closure = dc.static_closure(root, "tests/test_a.py")
            paths = {item["path"] for item in closure["files"]}
            self.assertTrue(closure["supported"], closure["unsupported"])
            self.assertIn("pkg/a.py", paths)
            self.assertIn("pkg/helper.py", paths)
            self.assertIn("tests/conftest.py", paths)
            self.assertIn("pyproject.toml", paths)
            self.assertNotIn("pkg/b.py", paths)

    def test_static_resolver_marks_dynamic_import_unsupported(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            (root / "tests").mkdir()
            (root / "tests/test_dynamic.py").write_text(
                "import importlib\nmodule = importlib.import_module(name_from_env)\n")
            closure = dc.static_closure(root, "tests/test_dynamic.py")
            self.assertFalse(closure["supported"])
            self.assertTrue(any(x.startswith("dynamic:") for x in closure["unsupported"]))

    def test_static_resolver_marks_unbound_file_input_unsupported(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            (root / "tests").mkdir()
            (root / "tests/test_file.py").write_text(
                "from pathlib import Path\nDATA = Path('data.txt').read_text()\n")
            closure = dc.static_closure(root, "tests/test_file.py")
            self.assertFalse(closure["supported"])
            self.assertTrue(any(x.startswith("unbound-file-input:")
                                for x in closure["unsupported"]))

    def test_static_resolver_fails_closed_for_runtime_and_unknown_imports(self):
        examples = {
            "datetime": "import datetime\ndatetime.datetime.now()\n",
            "datetime_alias": "from datetime import datetime as clock\nclock.now()\n",
            "time_alias": "from time import time as clock\nclock()\n",
            "entropy": "import os\nos.urandom(8)\n",
            "unknown_external": "import unreviewed_runtime_package\n",
            "filesystem_probe": "from pathlib import Path\nPath('secret').exists()\n",
            "reflection": "value = getattr(object(), 'clock')\n",
        }
        for name, source in examples.items():
            with self.subTest(name=name), tempfile.TemporaryDirectory() as temp:
                root = Path(temp)
                (root / "tests").mkdir()
                (root / "tests/test_runtime.py").write_text(source)
                closure = dc.static_closure(root, "tests/test_runtime.py")
                self.assertFalse(closure["supported"])
                self.assertTrue(closure["unsupported"], name)

    def test_selective_reuse_and_whole_wheel_digest_is_provenance(self):
        parent, child = inputs()
        child["wheel"]["artifact_sha256"] = sha("a different full artifact")
        child["wheel"]["manifest_sha256"] = dc.digest({k: v for k, v in child["wheel"].items()
                                                         if k != "manifest_sha256"})
        child["tests"]["test_q"]["files"][0]["sha256"] = sha("module-q-v2")
        child["wheel"]["members"][1] = member("pkg/q.py", "src/q.py", "module-q-v2")
        child["wheel"]["manifest_sha256"] = dc.digest({k: v for k, v in child["wheel"].items()
                                                         if k != "manifest_sha256"})
        result = dc.predict(parent, child)
        self.assertEqual(result["decisions"]["test_p"]["decision"], "REUSE")
        self.assertEqual(result["decisions"]["test_q"]["decision"], "RERUN")

    def test_global_lock_change_reruns_affected_suite(self):
        parent, child = inputs()
        child["uv_lock_sha256"] = sha("new lock")
        result = dc.predict(parent, child)
        self.assertEqual({x["decision"] for x in result["decisions"].values()}, {"RERUN"})

    def test_shared_profile_and_suite_changes_rerun_each_affected_test(self):
        for field in ("profile_sha256", "suite_sha256"):
            with self.subTest(field=field):
                parent, child = inputs()
                child[field] = sha("changed " + field)
                result = dc.predict(parent, child)
                self.assertEqual(
                    {item["decision"] for item in result["decisions"].values()},
                    {"RERUN"})

    def test_missing_prechild_binding_for_parent_input_is_unverifiable(self):
        parent, child = inputs()
        parent["trace"]["tests"]["test_p"] = {
            "env:MODE": {"state": "PINNED", "sha256": sha("prod")}}
        result = dc.predict(parent, child)
        self.assertEqual(result["decisions"]["test_p"]["decision"], "UNVERIFIABLE")

    def test_changed_parent_dynamic_input_forces_rerun(self):
        parent, child = inputs()
        value = {"state": "PINNED", "sha256": sha("one")}
        parent["trace"]["tests"]["test_p"] = {"env:MODE": value}
        child["tests"]["test_p"]["pre_inputs"] = {
            "env:MODE": {"state": "PINNED", "sha256": sha("two")}}
        result = dc.predict(parent, child)
        self.assertEqual(result["decisions"]["test_p"]["decision"], "RERUN")

    def test_child_validation_is_postdecision_and_separate(self):
        parent, child = inputs()
        prediction = dc.predict(parent, child)
        before = copy.deepcopy(prediction)
        validation = {"schema": dc.VALIDATION_SCHEMA, "child_revision": child["revision"],
                      "tests": {"test_p": {"trace_coverage": "complete",
                                             "inputs": {"runtime:data.txt": {
                                                 "state": "PINNED", "sha256": sha("new")}},
                                             "status": "PASSED"}}}
        verdict = dc.validate_prediction(prediction, validation)
        self.assertEqual(verdict["verdicts"]["test_p"]["validity"], "INVALID")
        self.assertEqual(verdict["verdicts"]["test_p"]["empirical"], "UNVERIFIABLE")
        self.assertEqual(prediction, before)
        self.assertNotIn("child_validation", inspect.signature(dc.predict).parameters)
        with self.assertRaises(TypeError):
            dc.predict(parent, child, validation)

    def test_child_trace_exposes_each_preregistered_omitted_input_class(self):
        parent, child = inputs()
        prediction = dc.predict(parent, child)
        omitted = (
            "runtime:file:omitted.txt", "runtime:subprocess:input",
            "runtime:clock:wall", "runtime:entropy:bytes",
            "runtime:network:socket",
        )
        for name in omitted:
            with self.subTest(name=name):
                result = dc.validate_prediction(prediction, {
                    "schema": dc.VALIDATION_SCHEMA,
                    "child_revision": child["revision"],
                    "tests": {"test_p": {
                        "trace_coverage": "complete",
                        "inputs": {name: {"state": "PINNED", "sha256": sha(name)}},
                        "status": "PASSED",
                    }},
                })
                self.assertEqual(result["verdicts"]["test_p"]["validity"], "INVALID")
                self.assertEqual(prediction["decisions"]["test_p"]["decision"], "REUSE")

    def test_unmapped_or_incomplete_wheel_fails_closed(self):
        parent, child = inputs()
        parent["wheel"]["inventory_complete"] = False
        parent["wheel"]["manifest_sha256"] = dc.digest({k: v for k, v in parent["wheel"].items()
                                                          if k != "manifest_sha256"})
        result = dc.predict(parent, child)
        self.assertTrue(all(x["decision"] == "UNVERIFIABLE"
                            for x in result["decisions"].values()))

    def test_wheel_member_byte_mismatch_fails_closed(self):
        parent, child = inputs()
        child["wheel"]["members"][0]["installed_sha256"] = sha("different installed bytes")
        child["wheel"]["manifest_sha256"] = dc.digest({k: v for k, v in child["wheel"].items()
                                                         if k != "manifest_sha256"})
        result = dc.predict(parent, child)
        self.assertTrue(all(x["decision"] == "UNVERIFIABLE"
                            for x in result["decisions"].values()))

    def test_test_reference_to_unmapped_wheel_member_fails_closed(self):
        parent, child = inputs()
        child["tests"]["test_p"]["package_members"] = ["pkg/missing.py"]
        result = dc.predict(parent, child)
        self.assertEqual(result["decisions"]["test_p"]["decision"], "UNVERIFIABLE")

    def test_generated_member_is_bound_to_all_source_inputs(self):
        parent, child = inputs()
        generated = {"path": "pkg/generated.txt",
                     "wheel_member_sha256": sha("generated bytes"),
                     "installed_sha256": sha("generated bytes"),
                     "generated": {"producer": "fixed-generator-v1",
                                   "inputs": [{"path": "src/p.py", "sha256": sha("module-p-v1")}]}}
        for snapshot in (parent, child):
            snapshot["wheel"]["members"].append(generated)
            snapshot["wheel"]["manifest_sha256"] = dc.digest({k: v for k, v in snapshot["wheel"].items()
                                                                if k != "manifest_sha256"})
            snapshot["tests"]["test_p"]["package_members"].append("pkg/generated.txt")
        result = dc.predict(parent, child)
        self.assertEqual(result["decisions"]["test_p"]["decision"], "REUSE")
        for snapshot in (parent, child):
            snapshot["wheel"]["members"][2]["generated"]["inputs"][0]["sha256"] = sha("wrong source")
            snapshot["wheel"]["manifest_sha256"] = dc.digest({k: v for k, v in snapshot["wheel"].items()
                                                                if k != "manifest_sha256"})
        result = dc.predict(parent, child)
        self.assertEqual(result["decisions"]["test_p"]["decision"], "UNVERIFIABLE")

    def test_trace_gap_fails_closed_per_child_test(self):
        parent, child = inputs()
        parent["trace"]["coverage"] = "gap"
        result = dc.predict(parent, child)
        self.assertTrue(all(x["decision"] == "UNVERIFIABLE"
                            for x in result["decisions"].values()))

    def test_prediction_packet_tampering_is_rejected(self):
        parent, child = inputs()
        prediction = dc.predict(parent, child)
        validation = {"schema": dc.VALIDATION_SCHEMA, "child_revision": child["revision"],
                      "tests": {"test_p": {"trace_coverage": "complete", "inputs": {},
                                             "status": "PASSED"}}}
        prediction["decisions"]["test_p"]["decision"] = "RERUN"
        with self.assertRaisesRegex(ValueError, "packet digest mismatch"):
            dc.validate_prediction(prediction, validation)

    def test_child_only_test_is_rerun_and_parent_only_is_retired(self):
        parent, child = inputs()
        del child["tests"]["test_q"]
        child["tests"]["test_new"] = child_record("test_new", "src/p.py", "module-p-v1", "pkg/p.py")
        result = dc.predict(parent, child)
        self.assertEqual(set(result["decisions"]), {"test_p", "test_new"})
        self.assertEqual(result["decisions"]["test_new"]["decision"], "RERUN")

    def test_complete_prior_failure_is_reused_only_as_failure(self):
        parent, child = inputs()
        parent["tests"]["test_p"]["status"] = "FAILED"
        prediction = dc.predict(parent, child)
        self.assertEqual(prediction["decisions"]["test_p"]["prior_status"], "FAILED")
        validation = {"schema": dc.VALIDATION_SCHEMA, "child_revision": child["revision"],
                      "tests": {"test_p": {"trace_coverage": "complete", "inputs": {},
                                             "status": "FAILED"}}}
        self.assertEqual(dc.validate_prediction(prediction, validation)["verdicts"]["test_p"]["empirical"],
                         "AGREEMENT")
        validation["tests"]["test_p"]["status"] = "PASSED"
        self.assertEqual(dc.validate_prediction(prediction, validation)["verdicts"]["test_p"]["empirical"],
                         "FALSE_REUSE")

    def test_prediction_deterministic(self):
        parent, child = inputs()
        first = dc.predict(parent, child)
        second = dc.predict(parent, child)
        self.assertEqual(first, second)
        self.assertEqual(first["packet_sha256"], dc.digest({
            key: value for key, value in first.items() if key != "packet_sha256"}))
        self.assertEqual(dc.canonical_bytes(first), dc.canonical_bytes(second))

    def test_prediction_output_is_created_once_and_not_overwritten(self):
        packet = dc.predict(*inputs())
        with tempfile.TemporaryDirectory() as temp:
            output = Path(temp) / "decision.json"
            dc.write_sealed_packet_once(output, packet)
            original = output.read_bytes()
            altered = {**packet, "decisions": {"test_p": {"decision": "RERUN"}}}
            with self.assertRaises(FileExistsError):
                dc.write_sealed_packet_once(output, altered)
            self.assertEqual(output.read_bytes(), original)

    def test_child_result_or_trace_fields_are_rejected_before_prediction(self):
        parent, child = inputs()
        child["child_trace"] = {"test_p": {}}
        result = dc.predict(parent, child)
        self.assertTrue(all(x["decision"] == "UNVERIFIABLE"
                            for x in result["decisions"].values()))
        parent, child = inputs()
        child["tests"]["test_p"]["status"] = "FAILED"
        result = dc.predict(parent, child)
        self.assertTrue(all(x["decision"] == "UNVERIFIABLE"
                            for x in result["decisions"].values()))

    def test_cost_ledger_requires_unique_edges_and_sealed_reuse_binding(self):
        packet_body = {
            "schema": dc.PACKET_SCHEMA,
            "parent_revision": "1" * 40,
            "child_revision": "2" * 40,
            "parent_input_sha256": sha("parent"),
            "child_input_sha256": sha("child"),
            "decisions": {
                "test_p": {"decision": "REUSE"},
                "test_q": {"decision": "RERUN"},
            },
        }
        packet = {**packet_body, "packet_sha256": dc.digest(packet_body)}
        edge = packet_body["parent_revision"] + ".." + packet_body["child_revision"]
        row = {key: 1 for key in dc.COST_KEYS}
        row.update({"edge": edge, "prediction_sha256": packet["packet_sha256"],
                    "shared_setup_allocated": 2, "full_suite_seconds": 20,
                    "validation_seconds": 60, "reused_test_seconds": {"test_p": 10}})
        summary = dc.summarize_cost([row], {edge: packet})
        self.assertEqual(summary["decision_cost_seconds"], 14)
        self.assertEqual(summary["validation_cost_seconds"], 60)
        self.assertEqual(summary["decision_cost_components_seconds"],
                         {key: 1.0 for key in dc.COST_KEYS})
        self.assertEqual(summary["net_estimated_saving_seconds"], -4)
        self.assertEqual(summary["edge_denominator"], 1)

        with self.assertRaisesRegex(ValueError, "duplicate edge"):
            dc.summarize_cost([row, dict(row)], {edge: packet})
        extra = dict(row, reused_test_seconds={"test_p": 10, "test_q": 50})
        with self.assertRaisesRegex(ValueError, "do not match sealed REUSE"):
            dc.summarize_cost([extra], {edge: packet})
        missing = dict(row, reused_test_seconds={})
        with self.assertRaisesRegex(ValueError, "do not match sealed REUSE"):
            dc.summarize_cost([missing], {edge: packet})
        unbound = dict(row, prediction_sha256=sha("other packet"))
        with self.assertRaisesRegex(ValueError, "binding mismatch"):
            dc.summarize_cost([unbound], {edge: packet})
        wrong_edge = dict(row, edge="unrelated-edge")
        with self.assertRaisesRegex(ValueError, "edge does not match prediction revisions"):
            dc.summarize_cost([wrong_edge], {"unrelated-edge": packet})
        del row["trace_processing"]
        with self.assertRaisesRegex(ValueError, "incomplete cost row"):
            dc.summarize_cost([row], {edge: packet})


if __name__ == "__main__":
    unittest.main()
