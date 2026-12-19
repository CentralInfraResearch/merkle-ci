#!/usr/bin/env python3
"""Bind synthetic pytest outcomes and selected traces to their raw artifacts.

This is a post-run evidence binder. Its output is never a completeness proof and
must not be supplied to `dc_001.predict`.
"""
from __future__ import annotations

import hashlib
import json
import os
from pathlib import Path
from typing import Any

from tools import dc_001 as dc
from tools import runtime_trace


SCHEMA = "CIR-01-DC-001/runtime-evidence-binding-v1"
RAW_ARTIFACTS = ("process-tree.strace", "python-audit.json", "synthetic.stdout",
                 "synthetic.stderr", "runtime-trace-report.json")


def sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def _parse_json_bytes(data: bytes, label: str) -> dict[str, Any]:
    """Parse the exact immutable byte sequence retained for provenance."""
    def unique(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
        value: dict[str, Any] = {}
        for key, item in pairs:
            if key in value:
                raise ValueError(f"duplicate JSON key: {key}")
            value[key] = item
        return value
    result = json.loads(data.decode("utf-8"), object_pairs_hook=unique,
                        parse_constant=lambda value: (_ for _ in ()).throw(
                            ValueError(f"non-finite JSON value: {value}")))
    if type(result) is not dict:
        raise ValueError(f"expected JSON object: {label}")
    return result


def bind_capture(project_root: Path, capture_dir: Path, *,
                 static_inputs: dict[str, list[dict[str, Any]]],
                 phase: str, source_revision: str,
                 input_snapshot: dict[str, Any],
                 prediction_packet: dict[str, Any] | None = None) -> dict[str, Any]:
    """Create a content-addressed relation between outcomes, inputs, and raw traces."""
    root = project_root.resolve(strict=True)
    capture = capture_dir.resolve(strict=True)
    if phase not in {"PARENT_EVIDENCE", "POST_DECISION_VALIDATION"}:
        raise ValueError("unsupported evidence phase")
    if type(source_revision) is not str or not dc.HEX40.fullmatch(source_revision):
        raise ValueError("invalid source revision for runtime evidence")
    if (type(input_snapshot) is not dict or input_snapshot.get("schema") != dc.SCHEMA
            or input_snapshot.get("revision") != source_revision
            or type(input_snapshot.get("tests")) is not dict):
        raise ValueError("runtime evidence input snapshot does not match the source revision")
    snapshot_inputs = {
        test_id: record.get("files") for test_id, record in input_snapshot["tests"].items()
        if type(record) is dict}
    if snapshot_inputs != static_inputs or len(snapshot_inputs) != len(input_snapshot["tests"]):
        raise ValueError("runtime evidence closures differ from the input snapshot")
    input_snapshot_sha256 = dc.digest(input_snapshot)
    if phase == "PARENT_EVIDENCE" and prediction_packet is not None:
        raise ValueError("parent evidence cannot bind a future prediction")
    if phase == "POST_DECISION_VALIDATION":
        if type(prediction_packet) is not dict or prediction_packet.get("schema") != dc.PACKET_SCHEMA:
            raise ValueError("post-decision evidence requires a sealed prediction packet")
        body = {key: value for key, value in prediction_packet.items() if key != "packet_sha256"}
        if prediction_packet.get("packet_sha256") != dc.digest(body):
            raise ValueError("prediction packet digest mismatch")
        if prediction_packet.get("child_revision") != source_revision:
            raise ValueError("runtime evidence revision differs from sealed prediction child")
        if prediction_packet.get("child_input_sha256") != input_snapshot_sha256:
            raise ValueError("child input digest differs from sealed prediction")

    raw_bytes: dict[str, bytes] = {}
    for name in RAW_ARTIFACTS:
        path = capture / name
        if path.is_symlink() or not path.is_file():
            raise ValueError(f"missing or unsafe raw capture artifact: {name}")
        raw_bytes[name] = path.read_bytes()

    report_bytes = raw_bytes["runtime-trace-report.json"]
    report = _parse_json_bytes(report_bytes, "runtime-trace-report.json")
    if (report.get("schema") != runtime_trace.SCHEMA
            or report.get("synthetic_only") is not True
            or report.get("trace_completeness") != "UNVERIFIABLE"
            or report.get("prediction_eligible") is not False):
        raise ValueError("capture is not a fail-closed synthetic trace report")
    report_body = {key: value for key, value in report.items() if key != "report_sha256"}
    if report.get("report_sha256") != sha256(runtime_trace._json_bytes(report_body)):
        raise ValueError("runtime trace report digest mismatch")
    artifacts = report.get("artifacts")
    if type(artifacts) is not dict:
        raise ValueError("capture artifact inventory missing")
    raw: dict[str, dict[str, Any]] = {}
    for name in RAW_ARTIFACTS:
        data = raw_bytes[name]
        digest = sha256(data)
        if name != "runtime-trace-report.json":
            key = {"process-tree.strace": "os_trace_sha256",
                   "python-audit.json": "python_audit_sha256",
                   "synthetic.stdout": "stdout_sha256",
                   "synthetic.stderr": "stderr_sha256"}[name]
            if artifacts.get(key) != digest:
                raise ValueError(f"raw artifact digest mismatch: {name}")
        raw[name] = {"path": name, "sha256": digest, "bytes": len(data)}

    audit = _parse_json_bytes(raw_bytes["python-audit.json"], "python-audit.json")
    if (audit.get("schema") != runtime_trace.SCHEMA
            or audit.get("trace_completeness") != "UNVERIFIABLE"
            or audit.get("prediction_eligible") is not False):
        raise ValueError("Python audit report violates fail-closed trace contract")
    test_records, events = audit.get("tests"), audit.get("python_audit_events")
    if type(test_records) is not dict or type(events) is not list or not test_records:
        raise ValueError("test result or event records missing")
    if set(test_records) != set(static_inputs):
        raise ValueError("executed test IDs and static-input inventory differ")

    by_test: dict[str, list[int]] = {test_id: [] for test_id in test_records}
    shared_indices: list[int] = []
    observed_unattributed: list[int] = []
    for index, event in enumerate(events):
        if type(event) is not dict:
            raise ValueError("malformed audit event")
        test_id = event.get("test_id")
        if test_id is None:
            shared_indices.append(index)
        elif test_id in by_test:
            by_test[test_id].append(index)
        else:
            observed_unattributed.append(index)

    tests: dict[str, Any] = {}
    for test_id, record in sorted(test_records.items()):
        if (type(record) is not dict or record.get("started") is not True
                or record.get("ended") is not True
                or record.get("outcome") not in {
                    "PASSED", "FAILED", "SKIPPED", "XFAILED", "XPASSED", "COMPLETED"}):
            raise ValueError(f"incomplete raw pytest result: {test_id}")
        closure = static_inputs[test_id]
        if type(closure) is not list or not closure:
            raise ValueError(f"missing static closure for {test_id}")
        verified_inputs = []
        static_paths = set()
        for item in closure:
            if (type(item) is not dict or set(item) != {"path", "sha256", "mode"}
                    or type(item["path"]) is not str):
                raise ValueError(f"malformed static input for {test_id}")
            relative = dc._safe_path(item["path"], "runtime evidence input path")
            path = root / relative
            if path.is_symlink() or not path.is_file():
                raise ValueError(f"missing or unsafe static input: {relative}")
            content = path.read_bytes()
            if sha256(content) != item["sha256"]:
                raise ValueError(f"static input changed after collection: {relative}")
            verified_inputs.append({"path": relative, "sha256": item["sha256"],
                                    "mode": item["mode"]})
            static_paths.add(str(path.resolve()))
        event_ids = by_test[test_id]
        observed_paths = []
        for event_index in event_ids:
            event = events[event_index]
            path_value = event.get("path")
            if type(path_value) is str:
                observed = Path(path_value)
                if observed.is_absolute() and observed.is_relative_to(root):
                    observed_paths.append({
                        "path": observed.relative_to(root).as_posix(),
                        "static_closure_match": str(observed.resolve()) in static_paths,
                        "content_binding": "path-observation-only; bytes consumed are not proven",
                    })
        result_body = {key: record[key] for key in (
            "started", "ended", "outcome", "start_pid", "started_wall_ns",
            "end_pid", "ended_wall_ns") if key in record}
        tests[test_id] = {
            "result": result_body,
            "result_record_sha256": dc.digest(result_body),
            "static_inputs": sorted(verified_inputs, key=lambda x: x["path"].encode("utf-8")),
            "audit_event_indices": event_ids,
            "observed_project_paths": observed_paths,
        }

    body = {
        "schema": SCHEMA,
        "scope": "synthetic-only; observed evidence bindings, not completeness proof",
        "phase": phase,
        "source_revision": source_revision,
        "input_snapshot_sha256": input_snapshot_sha256,
        "prediction_packet_sha256": (prediction_packet.get("packet_sha256")
                                     if prediction_packet is not None else None),
        "project_root_name": root.name,
        "raw_artifacts": raw,
        "raw_audit_report_sha256": raw["python-audit.json"]["sha256"],
        "raw_os_trace_sha256": raw["process-tree.strace"]["sha256"],
        "shared_event_indices": shared_indices,
        "unattributed_event_indices": observed_unattributed,
        "tests": tests,
        "trace_completeness": "UNVERIFIABLE",
        "prediction_eligible": False,
        "limitations": [
            "selected Python audit events and strace output are observations, not proof of complete dependency coverage",
            "file-open events bind a path, not the exact bytes consumed",
            "process-tree syscalls cannot be reliably attributed to a specific test",
            "events outside the active pytest protocol are retained as shared observations",
        ],
    }
    body["binding_sha256"] = dc.digest(body)
    return body


def write_once(path: Path, record: dict[str, Any]) -> None:
    data = dc.canonical_bytes(record) + b"\n"
    fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    with os.fdopen(fd, "wb") as stream:
        stream.write(data)
        stream.flush()
        os.fsync(stream.fileno())
