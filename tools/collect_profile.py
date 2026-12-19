#!/usr/bin/env python3
"""Capture an isolated pytest collection and raw process trace.

This is a preparation tool, not a DC-001 completeness proof.  Its output is
always marked ineligible for VALID predictions until test-level attribution,
wheel-member mapping, dependency artifacts, and tracer controls are complete.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import time
from typing import Any


PLUGIN = r'''import json, os, sys
from pathlib import Path
import pytest
def pytest_collection_finish(session):
    ids = sorted(item.nodeid for item in session.items)
    Path(os.environ["DC001_COLLECTION_OUT"]).write_text(
        json.dumps({"nodeids": ids}, sort_keys=True, separators=(",", ":")) + "\n",
        encoding="utf-8")
def pytest_sessionfinish(session, exitstatus):
    interfaces = sorted(os.listdir("/sys/class/net"))
    routes = {}
    for path in ("/proc/net/route", "/proc/net/ipv6_route"):
        try:
            lines = Path(path).read_text(encoding="ascii").splitlines()
        except OSError:
            lines = None
        routes[path] = lines[1:] if lines is not None and lines else None
    Path(os.environ["DC001_COLLECTION_STATUS"]).write_text(
        json.dumps({"exitstatus": exitstatus, "collected": len(session.items),
                    "python_version": sys.version.split()[0],
                    "pytest_version": pytest.__version__,
                    "network_namespace": os.readlink("/proc/self/ns/net"),
                    "network_interfaces": interfaces, "network_routes": routes},
                   sort_keys=True, separators=(",", ":")) + "\n", encoding="utf-8")
'''


def sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def git(root: Path, *args: str) -> str:
    result = subprocess.run(["git", "-C", str(root), *args], check=True,
                            stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    return result.stdout.decode("utf-8", "strict").strip()


def _routes_are_loopback_only(routes: Any) -> bool:
    if (type(routes) is not dict
            or set(routes) != {"/proc/net/route", "/proc/net/ipv6_route"}):
        return False
    for path, entries in routes.items():
        if type(entries) is not list:
            return False
        for entry in entries:
            if type(entry) is not str or not entry.split():
                return False
            fields = entry.split()
            interface = fields[0] if path == "/proc/net/route" else fields[-1]
            if interface != "lo":
                return False
    return True


def collect(root: Path, output: Path, *, pytest_bin: str = "pytest",
            strace_bin: str = "strace", bwrap_bin: str = "bwrap") -> dict[str, Any]:
    root = root.resolve(strict=True)
    if not root.is_dir() or root.is_symlink():
        raise ValueError("project root must be a real directory")
    output.mkdir(parents=True, exist_ok=False)
    network_mode = os.environ.get("CIR01_NETWORK_ISOLATION", "bwrap")
    if network_mode not in {"bwrap", "docker-network-none"}:
        raise ValueError(f"unsupported collection network isolation mode: {network_mode}")
    docker_path = shutil.which("docker") if network_mode == "docker-network-none" else None
    image = os.environ.get("CIR01_COLLECTION_IMAGE") if network_mode == "docker-network-none" else None
    if network_mode == "docker-network-none":
        if not docker_path or not image:
            raise RuntimeError("docker and CIR01_COLLECTION_IMAGE are required for docker-network-none")
        inspect = subprocess.run([docker_path, "image", "inspect", "--format", "{{.Id}}", image],
                                 stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                                 text=True, timeout=30, check=False)
        if inspect.returncode != 0 or not inspect.stdout.strip().startswith("sha256:"):
            raise RuntimeError("collection container image is missing or has no immutable image ID")
        image_id = inspect.stdout.strip()
        version = subprocess.run([docker_path, "run", "--rm", "--network", "none", "--read-only",
                                  "--cap-drop", "ALL", "--security-opt", "no-new-privileges:true",
                                  image, "strace", "--version"], stdout=subprocess.PIPE,
                                 stderr=subprocess.PIPE, text=True, timeout=30, check=False)
        if version.returncode != 0 or not version.stdout.strip():
            raise RuntimeError("cannot verify strace inside the isolated collection image")
        strace_version = version.stdout.splitlines()[0]
        pytest_path = "pytest"
        strace_path = "strace"
        bwrap_path = None
        unshare_path = None
    else:
        pytest_path = shutil.which(pytest_bin)
        strace_path = shutil.which(strace_bin)
        bwrap_path = shutil.which(bwrap_bin)
        if not (pytest_path and strace_path and bwrap_path):
            raise RuntimeError("required collector tool unavailable")
        image_id = None
        unshare_path = None
        version = subprocess.run([strace_path, "--version"], stdout=subprocess.PIPE,
                                 stderr=subprocess.STDOUT, text=True, timeout=30, check=True)
        strace_version = version.stdout.splitlines()[0]

    revision = git(root, "rev-parse", "HEAD")
    if len(revision) != 40 or any(c not in "0123456789abcdef" for c in revision):
        raise ValueError("invalid checked-out commit")
    dirty = git(root, "status", "--porcelain", "--untracked-files=all")
    if dirty:
        raise ValueError("project checkout is not clean")

    plugin_path = output / "dc001_collect_plugin.py"
    plugin_path.write_text(PLUGIN, encoding="utf-8")
    collection_path = output / "collection.json"
    status_path = output / "collection-status.json"
    trace_path = output / "collection.strace"
    stdout_path = output / "pytest.stdout"
    stderr_path = output / "pytest.stderr"

    # The source tree is read-only, network namespace is absent, and only the
    # dedicated output directory is writable.  Plugin autoload is disabled so
    # undeclared ambient plugins cannot silently alter collection.
    out_mount = "/tmp/out"
    inner = [strace_path, "-f", "-qq", "-e", "trace=%file,%process,%network,%clock",
             "-o", f"{out_mount}/collection.strace", pytest_path, "--collect-only", "-q",
             "-p", "dc001_collect_plugin"]
    env_values = ["--setenv", "PYTHONPATH", f"{out_mount}:/project",
                  "--setenv", "PYTEST_DISABLE_PLUGIN_AUTOLOAD", "1",
                  "--setenv", "PYTHONDONTWRITEBYTECODE", "1",
                  "--setenv", "DC001_COLLECTION_OUT", f"{out_mount}/collection.json",
                  "--setenv", "DC001_COLLECTION_STATUS", f"{out_mount}/collection-status.json"]
    if network_mode == "docker-network-none":
        docker_env = ["--env", "PYTHONPATH=/tmp/out:/project", "--env",
                      "PYTEST_DISABLE_PLUGIN_AUTOLOAD=1", "--env", "PYTHONDONTWRITEBYTECODE=1",
                      "--env", "DC001_COLLECTION_OUT=/tmp/out/collection.json", "--env",
                      "DC001_COLLECTION_STATUS=/tmp/out/collection-status.json"]
        command = [docker_path, "run", "--rm", "--network", "none", "--read-only",
                   "--cap-drop", "ALL", "--security-opt", "no-new-privileges:true",
                   "--pids-limit", "128", "--tmpfs", "/tmp:rw,noexec,nosuid,nodev,size=64m",
                   "--mount", f"type=bind,src={root},dst=/project,readonly",
                   "--mount", f"type=bind,src={output},dst=/tmp/out",
                   "--workdir", "/project", "--user", f"{os.getuid()}:{os.getgid()}",
                   *docker_env, image, *inner]
    else:
        command = [bwrap_path, "--die-with-parent", "--unshare-net", "--ro-bind", "/", "/",
                   "--dev", "/dev", "--proc", "/proc", "--tmpfs", "/tmp",
                   "--dir", out_mount, "--bind", str(output), out_mount,
                   "--ro-bind", str(root), "/project",
                   "--chdir", "/project", *env_values, "--", *inner]
    started = time.monotonic()
    completed = subprocess.run(command, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                               timeout=180, check=False)
    duration = time.monotonic() - started
    stdout_path.write_bytes(completed.stdout)
    stderr_path.write_bytes(completed.stderr)

    collection = json.loads(collection_path.read_text(encoding="utf-8")) if collection_path.exists() else None
    status = json.loads(status_path.read_text(encoding="utf-8")) if status_path.exists() else None
    trace = trace_path.read_bytes() if trace_path.exists() else b""
    network_namespace = status.get("network_namespace") if isinstance(status, dict) else None
    network_interfaces = status.get("network_interfaces") if isinstance(status, dict) else None
    network_routes = status.get("network_routes") if isinstance(status, dict) else None
    network_namespace_isolated = (type(network_namespace) is str
                                  and network_namespace.startswith("net:[")
                                  and network_namespace != os.readlink("/proc/self/ns/net")
                                  and type(network_interfaces) is list
                                  and all(type(name) is str for name in network_interfaces)
                                  and not any(name != "lo" for name in network_interfaces)
                                  and _routes_are_loopback_only(network_routes))
    profile_files = {}
    for relative in ("pyproject.toml", "pytest.ini", "tox.ini", "setup.cfg", "uv.lock"):
        candidate = root / relative
        if candidate.is_file() and not candidate.is_symlink():
            profile_files[relative] = sha256(candidate.read_bytes())
    nodeids = collection.get("nodeids") if isinstance(collection, dict) else None
    valid_collection = (completed.returncode == 0 and isinstance(nodeids, list)
                        and bool(nodeids) and nodeids == sorted(set(nodeids))
                        and isinstance(status, dict) and status.get("exitstatus") == 0
                        and status.get("collected") == len(nodeids) and bool(trace)
                        and network_namespace_isolated)
    report = {
        "schema": "CIR-01-DC-001/collection-capture-v1",
        "source_commit": revision,
        "collection_status": "CAPTURED" if valid_collection else "UNVERIFIABLE",
        "nodeids": nodeids if valid_collection else None,
        "nodeids_sha256": sha256((json.dumps(nodeids, ensure_ascii=False,
            separators=(",", ":")) + "\n").encode()) if valid_collection else None,
        "profile_file_sha256": profile_files,
        "tool_versions": {
            "python": status.get("python_version") if isinstance(status, dict) else None,
            "pytest": status.get("pytest_version") if isinstance(status, dict) else None,
            "strace": strace_version,
            "pytest_executable": pytest_path,
            "strace_executable": strace_path,
            "bubblewrap_executable": bwrap_path,
            "collection_image_id": image_id,
            "docker_executable": docker_path,
        },
        "exit_code": completed.returncode,
        "duration_seconds": round(duration, 6),
        "network_isolation_mode": network_mode,
        "network_namespace": network_namespace,
        "network_interfaces": network_interfaces,
        "network_routes": network_routes,
        "network_namespace_isolated": network_namespace_isolated,
        "artifacts": {
            "trace_sha256": sha256(trace),
            "stdout_sha256": sha256(completed.stdout),
            "stderr_sha256": sha256(completed.stderr),
        },
        "trace_scope": "collection_process_tree_syscalls_only",
        "trace_completeness": "UNVERIFIED",
        "prediction_eligible": False,
        "blocking_gaps": [
            "no_test_level_runtime_trace_attribution",
            "no_wheel_member_inventory_or_installed_byte_verification",
            "no_dependency_artifact_lock_and_offline_resolution",
            "no_tracer_conformance_controls_for_clock_entropy_or_vdso",
            "no_signature_or_external_timestamp_for_evidence_origin",
        ],
    }
    encoded = json.dumps(report, ensure_ascii=False, sort_keys=True, indent=2) + "\n"
    (output / "collection-report.json").write_text(encoded, encoding="utf-8")
    return report


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("project_root", type=Path)
    parser.add_argument("output_dir", type=Path)
    args = parser.parse_args()
    try:
        result = collect(args.project_root, args.output_dir)
    except (OSError, ValueError, RuntimeError, subprocess.SubprocessError) as exc:
        print(f"UNVERIFIABLE: {exc}", file=sys.stderr)
        return 2
    print(json.dumps(result, sort_keys=True))
    return 0 if result["collection_status"] == "CAPTURED" else 2


if __name__ == "__main__":
    raise SystemExit(main())
