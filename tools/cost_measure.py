#!/usr/bin/env python3
"""Measured phase costs for synthetic CIR-01 runs; never infers missing costs."""
from __future__ import annotations

from contextlib import contextmanager
import json
import os
from pathlib import Path
import resource
import time
from typing import Any, Iterator

from tools import dc_001 as dc


SCHEMA = "CIR-01-DC-001/synthetic-cost-observation-v1"


def _io_read_bytes() -> int | None:
    try:
        for line in Path("/proc/self/io").read_text(encoding="ascii").splitlines():
            if line.startswith("read_bytes:"):
                return int(line.split(":", 1)[1].strip())
    except (OSError, ValueError):
        return None
    return None


def _rss_bytes(value: int) -> int:
    # Linux reports KiB; macOS reports bytes. The supported hosted runner is Linux.
    return value * 1024 if os.name == "posix" and Path("/proc/self/status").exists() else value


class CostRecorder:
    """Record wall time for real stage work and resource counters when observable.

    `ru_maxrss` is a process-lifetime high-water mark, not a phase-isolated peak;
    per-phase values are therefore labeled as high-water observations. `/proc/self/io`
    covers this process only, not subprocess descendants. Neither limitation is
    converted into a zero-valued measurement.
    """

    def __init__(self) -> None:
        self._rows: dict[str, dict[str, Any]] = {}

    @contextmanager
    def measure(self, category: str) -> Iterator[None]:
        if category not in dc.COST_KEYS:
            raise ValueError(f"unknown preregistered cost category: {category}")
        if category in self._rows:
            raise ValueError(f"duplicate measured cost category: {category}")
        wall_start = time.monotonic_ns()
        self_start = resource.getrusage(resource.RUSAGE_SELF)
        children_start = resource.getrusage(resource.RUSAGE_CHILDREN)
        read_start = _io_read_bytes()
        try:
            yield
        finally:
            wall_ns = time.monotonic_ns() - wall_start
            self_end = resource.getrusage(resource.RUSAGE_SELF)
            children_end = resource.getrusage(resource.RUSAGE_CHILDREN)
            read_end = _io_read_bytes()
            peak = max(self_end.ru_maxrss, children_end.ru_maxrss)
            self._rows[category] = {
                "wall_ns": wall_ns,
                "wall_seconds": wall_ns / 1_000_000_000,
                "cpu_seconds": ((self_end.ru_utime - self_start.ru_utime)
                                + (self_end.ru_stime - self_start.ru_stime)
                                + (children_end.ru_utime - children_start.ru_utime)
                                + (children_end.ru_stime - children_start.ru_stime)),
                "process_peak_rss_highwater_bytes": _rss_bytes(peak),
                "bytes_read_by_recorder_process": (
                    read_end - read_start if read_start is not None and read_end is not None
                    else None),
                "resource_scope": {
                    "cpu_seconds": "recorder process plus waited-for child processes",
                    "peak_memory": "process-lifetime high-water; not isolated to this phase",
                    "bytes_read": "physical read_bytes for recorder process only; descendants excluded",
                },
            }

    def report(self, *, require_all: bool = False) -> dict[str, Any]:
        missing = sorted(set(dc.COST_KEYS) - set(self._rows))
        if require_all and missing:
            raise ValueError(f"unmeasured preregistered cost categories: {', '.join(missing)}")
        body = {"schema": SCHEMA, "scope": "synthetic-only",
                "measured_categories": dict(sorted(self._rows.items())),
                "unmeasured_categories": missing,
                "trace_completeness": "UNVERIFIABLE",
                "prediction_eligible": False}
        body["observation_sha256"] = dc.digest(body)
        return body

    @staticmethod
    def write(path: Path, report: dict[str, Any]) -> None:
        data = dc.canonical_bytes(report) + b"\n"
        fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
        with os.fdopen(fd, "wb") as stream:
            stream.write(data)
            stream.flush()
            os.fsync(stream.fileno())


def cost_row(report: dict[str, Any], *, edge: str, prediction: dict[str, Any],
             shared_setup_allocated_seconds: float, full_suite_seconds: float,
             validation_seconds: float,
             reused_test_seconds: dict[str, float]) -> dict[str, Any]:
    """Build the existing DC-001 ledger row only from measured category records."""
    if report.get("schema") != SCHEMA or report.get("trace_completeness") != "UNVERIFIABLE":
        raise ValueError("unsupported or ineligible synthetic cost observation")
    measured = report.get("measured_categories")
    if type(measured) is not dict or set(measured) != set(dc.COST_KEYS):
        raise ValueError("every preregistered cost category needs a measurement")
    row: dict[str, Any] = {
        key: measured[key]["wall_seconds"] for key in dc.COST_KEYS
    }
    row.update({"edge": edge, "prediction_sha256": prediction.get("packet_sha256"),
                "shared_setup_allocated": shared_setup_allocated_seconds,
                "full_suite_seconds": full_suite_seconds,
                "validation_seconds": validation_seconds,
                "reused_test_seconds": reused_test_seconds})
    return row


def merge_reports(*reports: dict[str, Any], require_all: bool = True) -> dict[str, Any]:
    measured: dict[str, Any] = {}
    for report in reports:
        if (type(report) is not dict or report.get("schema") != SCHEMA
                or report.get("scope") != "synthetic-only"):
            raise ValueError("unsupported cost observation report")
        stages = report.get("measured_categories")
        if type(stages) is not dict:
            raise ValueError("cost report has no measured categories")
        for category, row in stages.items():
            if category not in measured:
                measured[category] = dict(row)
                continue
            previous = measured[category]
            measured[category] = {
                "wall_ns": previous["wall_ns"] + row["wall_ns"],
                "wall_seconds": previous["wall_seconds"] + row["wall_seconds"],
                "cpu_seconds": previous["cpu_seconds"] + row["cpu_seconds"],
                "process_peak_rss_highwater_bytes": max(
                    previous["process_peak_rss_highwater_bytes"],
                    row["process_peak_rss_highwater_bytes"]),
                "bytes_read_by_recorder_process": (
                    previous["bytes_read_by_recorder_process"]
                    + row["bytes_read_by_recorder_process"]
                    if previous["bytes_read_by_recorder_process"] is not None
                    and row["bytes_read_by_recorder_process"] is not None else None),
                "resource_scope": previous["resource_scope"],
                "aggregated_observations": previous.get("aggregated_observations", 1) + 1,
            }
    recorder = CostRecorder()
    recorder._rows = measured
    return recorder.report(require_all=require_all)
