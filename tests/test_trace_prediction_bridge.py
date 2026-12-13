"""End-to-end synthetic capture to predecision fail-closed control."""
import shutil
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
sys.path.insert(0, str(ROOT / "tests"))
import dc_001 as dc
import runtime_trace
from test_dc_001 import inputs, sha


@unittest.skipUnless(shutil.which("strace"), "strace unavailable")
class TracePredictionBridgeTests(unittest.TestCase):
    def test_real_capture_digest_reaches_decision_but_cannot_enable_reuse(self):
        with tempfile.TemporaryDirectory() as temp:
            base = Path(temp)
            project = base / "project"
            project.mkdir()
            (project / runtime_trace.SYNTHETIC_MARKER).write_text(
                runtime_trace.SYNTHETIC_MARKER_CONTENT, encoding="utf-8")
            (project / "input.txt").write_text("controlled input\\n", encoding="utf-8")
            (project / "test_input.py").write_text(
                "from pathlib import Path\\n"
                "def test_reads_input():\\n"
                "    assert Path('input.txt').read_text() == 'controlled input\\\\n'\\n",
                encoding="utf-8")

            report = runtime_trace.capture_synthetic(
                project, base / "capture",
                [sys.executable, "-m", "pytest", "-q", "-p", "tools.runtime_trace"],
            )
            self.assertEqual(report["capture_status"], "CAPTURED_SYNTHETIC")
            self.assertEqual(report["trace_completeness"], "UNVERIFIABLE")
            self.assertFalse(report["prediction_eligible"])

            parent, child = inputs()
            # Bind the observed report digest into the trace input. Its coverage
            # remains explicitly selected/incomplete; capture success cannot
            # upgrade that declaration to complete dependency evidence.
            parent["trace"] = {
                "coverage": "selected_events_only",
                "sha256": report["report_sha256"],
                "policy_sha256": sha("CIR-01 synthetic strace policy"),
                "tests": {},
            }
            packet = dc.predict(parent, child)
            self.assertEqual(
                {item["decision"] for item in packet["decisions"].values()},
                {"UNVERIFIABLE"},
            )
            self.assertTrue(all(
                item["reason"] == "parent trace coverage is incomplete"
                for item in packet["decisions"].values()
            ))


if __name__ == "__main__":
    unittest.main()