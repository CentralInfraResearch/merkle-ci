#!/usr/bin/env python3
"""Build DC-001 decision inputs from a pinned, local synthetic Python project.

This deliberately supports a narrow, offline pure-Python wheel profile. It is
not a general PEP 517 frontend, dependency resolver, or completeness proof for a
runtime trace. The existing DC-001 predictor remains the decision authority.
"""
from __future__ import annotations

import argparse
import base64
import csv
import hashlib
import io
import json
import os
from pathlib import Path, PurePosixPath
import re
import shutil
import stat
import subprocess
import sys
import tempfile
import tomllib
import zipfile
from typing import Any

from tools import collect_profile, dc_001 as dc
from tools.cost_measure import CostRecorder


SCHEMA = "CIR-01-DC-001/input-builder-v1"
DEPENDENCY_LOCK_SCHEMA = "CIR-01-DC-001/dependency-artifacts-lock-v1"
BUILD_LOCK_SCHEMA = "CIR-01-DC-001/synthetic-build-lock-v1"
CONFIG_PATHS = ("pyproject.toml", "pytest.ini", "tox.ini", "setup.cfg",
                "uv.lock", "build.lock.json", "dependency-artifacts.lock.json")
HEX256 = re.compile(r"[0-9a-f]{64}\Z")
WHEEL_NAME = re.compile(r"(?P<name>[A-Za-z0-9_.]+)-(?P<version>[A-Za-z0-9_.+!]+)-py3-none-any\.whl\Z")


def sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def canonical(value: Any) -> bytes:
    return json.dumps(value, ensure_ascii=False, sort_keys=True,
                      separators=(",", ":")).encode("utf-8")


def fail(message: str) -> None:
    raise ValueError(message)


def _read_regular(root: Path, relative: str) -> bytes:
    path = root / relative
    if path.is_symlink() or not path.is_file():
        fail(f"missing or unsafe required file: {relative}")
    resolved = path.resolve(strict=True)
    if not resolved.is_relative_to(root):
        fail(f"file escapes project root: {relative}")
    return resolved.read_bytes()


def _git(root: Path, *args: str) -> str:
    result = subprocess.run(["git", "--no-replace-objects", "-C", str(root), *args],
                            check=True, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    return result.stdout.decode("utf-8", "strict").strip()


def _assert_clean_revision(root: Path, revision: str) -> None:
    if _git(root, "rev-parse", "HEAD") != revision:
        fail("project HEAD changed during input construction")
    if _git(root, "status", "--porcelain", "--untracked-files=all"):
        fail("project checkout changed during input construction")


def _assert_revision_file(root: Path, revision: str, relative: str, data: bytes,
                          expected_mode: int | None = None) -> None:
    """Bind bytes read from the worktree to one regular Git blob at the pinned revision."""
    dc._safe_path(relative, "revision-bound source path")
    raw = subprocess.run(["git", "--no-replace-objects", "-C", str(root), "ls-tree", "-rz",
                          revision, "--", relative], check=True,
                         stdout=subprocess.PIPE, stderr=subprocess.PIPE).stdout
    entries = [item for item in raw.split(b"\0") if item]
    if len(entries) != 1 or b"\t" not in entries[0]:
        fail(f"source path is not a unique tracked blob at pinned revision: {relative}")
    metadata, path = entries[0].split(b"\t", 1)
    fields = metadata.decode("ascii", "strict").split()
    if path.decode("utf-8", "strict") != relative or len(fields) != 3 or fields[1] != "blob":
        fail(f"source path is not a regular Git blob: {relative}")
    mode = {"100644": 0o100644, "100755": 0o100755}.get(fields[0])
    if mode is None or (expected_mode is not None and mode != expected_mode):
        fail(f"unsupported or changed source mode: {relative}")
    pinned = subprocess.run(["git", "--no-replace-objects", "-C", str(root), "cat-file", "blob",
                             f"{revision}:{relative}"], check=True,
                            stdout=subprocess.PIPE, stderr=subprocess.PIPE).stdout
    if pinned != data:
        fail(f"worktree bytes differ from pinned Git blob: {relative}")


def _project(root: Path) -> tuple[dict[str, Any], bytes]:
    raw = _read_regular(root, "pyproject.toml")
    try:
        data = tomllib.loads(raw.decode("utf-8"))
    except (UnicodeDecodeError, tomllib.TOMLDecodeError) as error:
        fail(f"invalid pyproject.toml: {error}")
    project = data.get("project")
    synthetic = data.get("tool", {}).get("cir01", {}).get("synthetic")
    if type(project) is not dict or type(synthetic) is not dict:
        fail("synthetic profile requires [project] and [tool.cir01.synthetic]")
    name, version = project.get("name"), project.get("version")
    packages = synthetic.get("packages")
    if (type(name) is not str or not re.fullmatch(r"[A-Za-z0-9_.-]+", name)
            or type(version) is not str or not version
            or type(packages) is not list or not packages
            or any(type(p) is not str or not re.fullmatch(r"[A-Za-z_][A-Za-z0-9_]*", p)
                   for p in packages)
            or len(packages) != len(set(packages))):
        fail("invalid synthetic project name/version/package declaration")
    dependencies = project.get("dependencies", [])
    if type(dependencies) is not list:
        fail("project.dependencies must be a list")
    parsed_dependencies = []
    for requirement in dependencies:
        if type(requirement) is not str:
            fail("unsupported dependency requirement")
        match = re.fullmatch(r"([A-Za-z0-9_.-]+)==([A-Za-z0-9_.+!]+)", requirement)
        if not match:
            fail(f"dependency must be an exact pinned name==version: {requirement}")
        parsed_dependencies.append((match.group(1), match.group(2)))
    return {"name": name, "version": version, "packages": packages,
            "dependencies": parsed_dependencies}, raw


def _wheel_record(members: dict[str, bytes], record_path: str) -> bytes:
    output = io.StringIO(newline="")
    writer = csv.writer(output, lineterminator="\n")
    for name in sorted((*members.keys(), record_path), key=lambda x: x.encode("utf-8")):
        if name == record_path:
            writer.writerow((name, "", ""))
        else:
            data = members[name]
            encoded = base64.urlsafe_b64encode(hashlib.sha256(data).digest()).rstrip(b"=").decode()
            writer.writerow((name, "sha256=" + encoded, str(len(data))))
    return output.getvalue().encode("utf-8")


def _wheel_bytes(name: str, version: str, files: dict[str, bytes]) -> bytes:
    norm = re.sub(r"[-_.]+", "_", name)
    dist = f"{norm}-{version}.dist-info"
    all_files = dict(files)
    all_files[f"{dist}/METADATA"] = (
        f"Metadata-Version: 2.1\nName: {name}\nVersion: {version}\n\n"
    ).encode()
    all_files[f"{dist}/WHEEL"] = (
        "Wheel-Version: 1.0\nGenerator: cir01-synthetic-wheel-builder/1\n"
        "Root-Is-Purelib: true\nTag: py3-none-any\n"
    ).encode()
    record_path = f"{dist}/RECORD"
    all_files[record_path] = _wheel_record(all_files, record_path)
    output = io.BytesIO()
    with zipfile.ZipFile(output, "w", compression=zipfile.ZIP_STORED) as archive:
        for path in sorted(all_files, key=lambda x: x.encode("utf-8")):
            info = zipfile.ZipInfo(path, date_time=(1980, 1, 1, 0, 0, 0))
            info.compress_type = zipfile.ZIP_STORED
            info.create_system = 3
            info.external_attr = (stat.S_IFREG | 0o644) << 16
            archive.writestr(info, all_files[path])
    return output.getvalue()


def _verify_wheel(raw: bytes, filename: str) -> tuple[str, str, dict[str, bytes]]:
    match = WHEEL_NAME.fullmatch(filename)
    if not match:
        fail(f"unsupported or invalid wheel filename: {filename}")
    try:
        with zipfile.ZipFile(io.BytesIO(raw)) as archive:
            infos = archive.infolist()
            names = [item.filename for item in infos]
            if not names or len(names) != len(set(names)):
                fail("wheel is empty or contains duplicate members")
            for item in infos:
                p = PurePosixPath(item.filename)
                mode = item.external_attr >> 16
                if (p.is_absolute() or ".." in p.parts or "\\" in item.filename
                        or not item.filename or stat.S_ISLNK(mode) or item.is_dir()):
                    fail(f"unsafe or non-regular wheel member: {item.filename}")
            contents = {item.filename: archive.read(item) for item in infos}
    except (OSError, zipfile.BadZipFile, RuntimeError) as error:
        fail(f"invalid wheel ZIP: {error}")
    dist_infos = sorted({p.split("/", 1)[0] for p in contents if p.endswith(".dist-info/RECORD")})
    if len(dist_infos) != 1:
        fail("wheel must contain exactly one dist-info RECORD")
    dist = dist_infos[0]
    metadata_path, wheel_path, record_path = (f"{dist}/METADATA", f"{dist}/WHEEL", f"{dist}/RECORD")
    if not {metadata_path, wheel_path, record_path}.issubset(contents):
        fail("wheel dist-info metadata is incomplete")
    metadata = contents[metadata_path].decode("utf-8", "strict").splitlines()
    fields = {line.split(": ", 1)[0]: line.split(": ", 1)[1]
              for line in metadata if ": " in line}
    name, version = fields.get("Name"), fields.get("Version")
    if (not name or not version
            or re.sub(r"[-_.]+", "_", name).lower() != re.sub(r"[-_.]+", "_", match.group("name")).lower()
            or version != match.group("version")):
        fail("wheel filename and METADATA identity disagree")
    wheel_meta = contents[wheel_path].decode("utf-8", "strict").splitlines()
    tags = [line[5:] for line in wheel_meta if line.startswith("Tag: ")]
    if tags != ["py3-none-any"] or "Root-Is-Purelib: true" not in wheel_meta:
        fail("unsupported wheel tags or installation root")
    rows = list(csv.reader(io.StringIO(contents[record_path].decode("utf-8", "strict"), newline="")))
    recorded: dict[str, tuple[str, str]] = {}
    for row in rows:
        if len(row) != 3 or row[0] in recorded:
            fail("malformed or duplicate RECORD entry")
        recorded[row[0]] = (row[1], row[2])
    if set(recorded) != set(contents):
        fail("RECORD and archive member inventories differ")
    for path, data in contents.items():
        digest, size = recorded[path]
        if path == record_path:
            if digest or size:
                fail("RECORD self-entry must have empty digest and size")
            continue
        encoded = base64.urlsafe_b64encode(hashlib.sha256(data).digest()).rstrip(b"=").decode()
        if digest != "sha256=" + encoded or size != str(len(data)):
            fail(f"wheel RECORD byte digest/size mismatch: {path}")
    return name, version, contents


def _dependency_inputs(root: Path, project: dict[str, Any], project_root: Path,
                       revision: str | None = None) -> dict[str, str]:
    revision = revision or _git(root, "rev-parse", "HEAD")
    uv_raw = _read_regular(root, "uv.lock")
    build_raw = _read_regular(root, "build.lock.json")
    lock_raw = _read_regular(root, "dependency-artifacts.lock.json")
    _assert_revision_file(root, revision, "uv.lock", uv_raw)
    _assert_revision_file(root, revision, "build.lock.json", build_raw)
    _assert_revision_file(root, revision, "dependency-artifacts.lock.json", lock_raw)
    try:
        uv = tomllib.loads(uv_raw.decode("utf-8"))
        build = json.loads(build_raw, object_pairs_hook=dc._unique_pairs)
        artifact_lock = json.loads(lock_raw, object_pairs_hook=dc._unique_pairs)
    except (UnicodeDecodeError, tomllib.TOMLDecodeError, json.JSONDecodeError) as error:
        fail(f"invalid dependency/build lock: {error}")
    if type(uv) is not dict or type(uv.get("version")) is not int or type(uv.get("revision")) is not int:
        fail("uv.lock is not a versioned uv lockfile")
    if (type(build) is not dict or set(build) != {"schema", "backend", "builder_sha256", "requirements"}
            or build.get("schema") != BUILD_LOCK_SCHEMA
            or build.get("backend") != "cir01-synthetic-wheel-builder/v1"
            or build.get("builder_sha256") != sha256(Path(__file__).read_bytes())
            or build.get("requirements") != []):
        fail("build lock does not bind this exact offline synthetic builder")
    if (type(artifact_lock) is not dict or set(artifact_lock) != {"schema", "artifacts"}
            or artifact_lock.get("schema") != DEPENDENCY_LOCK_SCHEMA
            or type(artifact_lock.get("artifacts")) is not list):
        fail("invalid dependency artifact lock schema")
    packages = uv.get("package")
    if type(packages) is not list:
        fail("uv.lock package array missing")
    uv_packages: dict[tuple[str, str], list[dict[str, Any]]] = {}
    for pkg in packages:
        if type(pkg) is not dict or type(pkg.get("name")) is not str or type(pkg.get("version")) is not str:
            fail("malformed uv.lock package")
        key = (pkg["name"].lower().replace("_", "-").replace(".", "-"), pkg["version"])
        uv_packages.setdefault(key, []).append(pkg)
    expected_deps = {(n.lower().replace("_", "-").replace(".", "-"), v)
                     for n, v in project["dependencies"]}
    artifact_entries: dict[str, dict[str, str]] = {}
    filenames: set[str] = set()
    for entry in artifact_lock["artifacts"]:
        if (type(entry) is not dict or set(entry) != {"name", "version", "filename", "sha256"}
                or any(type(entry[k]) is not str for k in entry)):
            fail("malformed dependency artifact lock entry")
        if not HEX256.fullmatch(entry["sha256"]):
            fail("invalid dependency artifact SHA-256")
        if Path(entry["filename"]).name != entry["filename"] or entry["filename"] in filenames:
            fail("unsafe or duplicate dependency artifact filename")
        filenames.add(entry["filename"])
        key = (entry["name"].lower().replace("_", "-").replace(".", "-"), entry["version"])
        if key[0] in artifact_entries:
            fail(f"duplicate dependency artifact identity: {key[0]}")
        candidates = uv_packages.get(key, [])
        if len(candidates) != 1:
            fail(f"dependency artifact does not map to exactly one uv.lock package: {key}")
        wheel_match = [w for w in candidates[0].get("wheels", [])
                       if type(w) is dict and Path(w.get("url", "")).name == entry["filename"]]
        if len(wheel_match) != 1 or wheel_match[0].get("hash") != "sha256:" + entry["sha256"]:
            fail(f"dependency artifact lock conflicts with uv.lock: {entry['filename']}")
        artifact_path = project_root / "dependency-artifacts" / entry["filename"]
        if artifact_path.is_symlink() or not artifact_path.is_file():
            fail(f"locked dependency artifact missing or unsafe: {entry['filename']}")
        raw = artifact_path.read_bytes()
        _assert_revision_file(project_root, revision,
                              f"dependency-artifacts/{entry['filename']}", raw)
        if sha256(raw) != entry["sha256"]:
            fail(f"dependency artifact bytes differ from lock: {entry['filename']}")
        actual_name, actual_version, _ = _verify_wheel(raw, entry["filename"])
        if (actual_name.lower().replace("_", "-").replace(".", "-") != key[0]
                or actual_version != entry["version"]):
            fail("dependency wheel metadata disagrees with lock identity")
        artifact_entries[key[0]] = {"version": key[1], "filename": entry["filename"], "sha256": entry["sha256"]}
    if set(artifact_entries) != {name for name, _ in expected_deps}:
        fail("declared dependencies and locked artifact inventory differ")
    for name, version in expected_deps:
        if (name, version) not in uv_packages or name not in artifact_entries:
            fail(f"declared dependency is absent or not exactly locked: {name}=={version}")
    artifact_dir = project_root / "dependency-artifacts"
    if artifact_dir.is_symlink() or not artifact_dir.is_dir():
        fail("dependency artifact directory missing or unsafe")
    entries = list(artifact_dir.iterdir())
    if any(p.is_symlink() or not p.is_file() for p in entries):
        fail("dependency artifact directory contains a non-file or symlink")
    actual_files = {p.name for p in entries}
    if actual_files != filenames:
        fail("dependency artifact directory and lock inventory differ")
    return {"uv_lock_sha256": sha256(uv_raw), "build_lock_sha256": sha256(build_raw),
            "dependency_lock_sha256": sha256(lock_raw),
            "dependency_artifacts": {name: entry["sha256"]
                                     for name, entry in sorted(artifact_entries.items())}}


def _source_files(root: Path, project: dict[str, Any]) -> tuple[dict[str, bytes], dict[str, str]]:
    package_files: dict[str, bytes] = {}
    source_paths: dict[str, str] = {}
    for package in project["packages"]:
        candidates = [root / "src" / package, root / package]
        existing = [p for p in candidates if p.exists()]
        if len(existing) != 1 or existing[0].is_symlink() or not existing[0].is_dir():
            fail(f"package path must resolve uniquely to a real directory: {package}")
        package_root = existing[0]
        if not (package_root / "__init__.py").is_file():
            fail(f"package lacks __init__.py: {package}")
        files = sorted(package_root.rglob("*"), key=lambda p: p.as_posix().encode())
        for path in files:
            if path.is_symlink():
                fail(f"symlink in synthetic package: {path.relative_to(root)}")
            if not path.is_file():
                continue
            relative_source = path.relative_to(root).as_posix()
            relative_wheel = path.relative_to(package_root.parent).as_posix()
            if relative_wheel in package_files:
                fail(f"duplicate package wheel path: {relative_wheel}")
            package_files[relative_wheel] = path.read_bytes()
            source_paths[relative_wheel] = relative_source
    if not package_files:
        fail("synthetic package inventory is empty")
    return package_files, source_paths


def _materialize_and_verify_wheel(contents: dict[str, bytes], target: Path) -> None:
    """Materialize the verified pure wheel payload without executing installer hooks."""
    target.mkdir()
    for member, expected in contents.items():
        path = target / PurePosixPath(member)
        path.parent.mkdir(parents=True, exist_ok=True)
        if path.is_symlink() or path.exists():
            fail(f"wheel materialization collision: {member}")
        path.write_bytes(expected)
    actual_paths = {path.relative_to(target).as_posix() for path in target.rglob("*") if path.is_file()}
    if actual_paths != set(contents):
        fail("materialized wheel inventory differs from the archive")
    for member, expected in contents.items():
        path = target / PurePosixPath(member)
        if path.is_symlink() or not path.is_file() or path.read_bytes() != expected:
            fail(f"materialized wheel member differs byte-for-byte: {member}")


def build_input(project_root: Path, output_dir: Path, *, pytest_bin: str = "pytest",
                strace_bin: str = "strace", bwrap_bin: str = "bwrap") -> dict[str, Any]:
    """Capture real pytest node IDs and derive DC-001 input from local bytes."""
    cost = CostRecorder()
    with cost.measure("setup"):
        root = project_root.resolve(strict=True)
        if root.is_symlink() or not root.is_dir():
            fail("project root must be a real directory")
        if output_dir.exists():
            fail("output directory already exists")
        output_dir.mkdir(parents=True)
    with cost.measure("checkout"):
        revision = _git(root, "rev-parse", "HEAD")
        if not dc.HEX40.fullmatch(revision) or _git(root, "status", "--porcelain", "--untracked-files=all"):
            fail("project must be a clean, committed Git checkout")
    with cost.measure("verification"):
        project, pyproject_raw = _project(root)
        _assert_revision_file(root, revision, "pyproject.toml", pyproject_raw)
    # Validate every present profile input before invoking pytest so malformed
    # configuration cannot be hidden behind a collection failure.
        for relative in CONFIG_PATHS:
            path = root / relative
            if path.exists() or path.is_symlink():
                config_raw = _read_regular(root, relative)
                _assert_revision_file(root, revision, relative, config_raw)
    with cost.measure("lock_resolution"):
        lock_info = _dependency_inputs(root, project, root, revision)
    with cost.measure("collection"):
        capture = collect_profile.collect(root, output_dir / "capture", pytest_bin=pytest_bin,
                                          strace_bin=strace_bin, bwrap_bin=bwrap_bin)
    if capture.get("collection_status") != "CAPTURED" or capture.get("source_commit") != revision:
        capture_dir = output_dir / "capture"
        diagnostics = {}
        for name in ("pytest.stdout", "pytest.stderr"):
            path = capture_dir / name
            diagnostics[name] = path.read_text(encoding="utf-8", errors="replace")[-1600:] if path.exists() else None
        fail("actual pytest collection was incomplete or bound to another revision: "
             + json.dumps({"status": capture.get("collection_status"),
                           "source_commit": capture.get("source_commit"),
                           "expected_revision": revision,
                           "exit_code": capture.get("exit_code"),
                           "gaps": capture.get("blocking_gaps"),
                           "diagnostics": diagnostics}, sort_keys=True))
    _assert_clean_revision(root, revision)
    nodeids = capture.get("nodeids")
    if (type(nodeids) is not list or not nodeids or nodeids != sorted(set(nodeids))
            or capture.get("nodeids_sha256") != sha256((json.dumps(
                nodeids, ensure_ascii=False, separators=(",", ":")) + "\n").encode())):
        fail("pytest test inventory is missing, duplicate, or inconsistent")

    with cost.measure("child_build"):
        package_files, source_paths = _source_files(root, project)
        for member_path, source_path in source_paths.items():
            _assert_revision_file(root, revision, source_path, package_files[member_path])
        wheel_filename = f"{re.sub(r'[-_.]+', '_', project['name'])}-{project['version']}-py3-none-any.whl"
        wheel_raw = _wheel_bytes(project["name"], project["version"], package_files)
        wheel_path = output_dir / wheel_filename
        wheel_path.write_bytes(wheel_raw)
        actual_name, actual_version, wheel_contents = _verify_wheel(wheel_raw, wheel_filename)
        if actual_name != project["name"] or actual_version != project["version"]:
            fail("generated wheel identity disagrees with project metadata")
        with tempfile.TemporaryDirectory(prefix="cir01-wheel-image-") as install_dir:
            _materialize_and_verify_wheel(wheel_contents, Path(install_dir) / "site")

    with cost.measure("wheel_mapping"):
        builder_digest = sha256(Path(__file__).read_bytes())
        wheel_members = []
        dist_prefix = f"{re.sub(r'[-_.]+', '_', project['name'])}-{project['version']}.dist-info/"
        for member, data in sorted(wheel_contents.items(), key=lambda pair: pair[0].encode("utf-8")):
            digest = sha256(data)
            if member in source_paths:
                source_rel = source_paths[member]
                source_data = _read_regular(root, source_rel)
                if source_data != data:
                    fail(f"wheel member is not byte-bound to source: {member}")
                wheel_members.append({"path": member, "wheel_member_sha256": digest,
                                      "installed_sha256": digest, "source_path": source_rel,
                                      "source_sha256": sha256(source_data)})
            elif member.startswith(dist_prefix):
                wheel_members.append({"path": member, "wheel_member_sha256": digest,
                                      "installed_sha256": digest,
                                      "generated": {"producer": f"cir01-synthetic-wheel-builder/v1:{builder_digest}",
                                                    "inputs": [{"path": "pyproject.toml",
                                                                "sha256": sha256(pyproject_raw)}]}})
            else:
                fail(f"wheel member lacks source or generated provenance: {member}")
        manifest_body = {"artifact_sha256": sha256(wheel_raw), "inventory_complete": True,
                         "members": wheel_members}
        wheel_manifest = {**manifest_body, "manifest_sha256": dc.digest(manifest_body)}

    profile_files = {}
    for relative in CONFIG_PATHS:
        path = root / relative
        if path.exists() or path.is_symlink():
            config_raw = _read_regular(root, relative)
            _assert_revision_file(root, revision, relative, config_raw)
            profile_files[relative] = sha256(config_raw)
    python_version = capture["tool_versions"].get("python") or sys.version.split()[0]
    pytest_version = capture["tool_versions"].get("pytest") or subprocess.run(
        [pytest_bin, "--version"], check=True, stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT, text=True).stdout.strip()
    strace_version = capture["tool_versions"].get("strace") or subprocess.run(
        [strace_bin, "--version"], check=True, stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT, text=True).stdout.splitlines()[0]
    bwrap_version = (subprocess.run([bwrap_bin, "--version"], check=True,
                                    stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                                    text=True).stdout.strip()
                     if capture["tool_versions"].get("bubblewrap_executable") else None)
    profile = {"python": python_version, "pytest": pytest_version,
               "strace": strace_version, "bubblewrap": bwrap_version,
               "collector_schema": capture["schema"],
               "collection_image_id": capture["tool_versions"].get("collection_image_id"),
               "collector_plugin_sha256": sha256(collect_profile.PLUGIN.encode()),
               "command": [pytest_bin, "--collect-only", "-q", "-p", "dc001_collect_plugin"],
               "plugin_autoload": False,
               "network": {"mode": capture["network_isolation_mode"],
                           "interfaces": capture["network_interfaces"],
                           "routes": capture["network_routes"],
                           "isolated": capture["network_namespace_isolated"]},
               "config_files": profile_files}
    suite_sha = dc.digest({"domain": "CIR-01-DC-001/suite-manifest/v1", "nodeids": nodeids})
    profile_sha = dc.digest({"domain": "CIR-01-DC-001/profile/v1", "profile": profile})

    tests: dict[str, Any] = {}
    closure_report: dict[str, dict[str, Any]] = {}
    with cost.measure("static_resolution"):
        for test_id in nodeids:
            if type(test_id) is not str or "::" not in test_id:
                fail(f"unsupported pytest node ID: {test_id!r}")
            test_path = test_id.split("::", 1)[0]
            closure = dc.static_closure(root, test_path, config_paths=CONFIG_PATHS)
            for item in closure["files"]:
                path = root / item["path"]
                data = _read_regular(root, item["path"])
                mode = 0o100755 if path.stat().st_mode & 0o111 else 0o100644
                if sha256(data) != item["sha256"] or mode != item["mode"]:
                    fail(f"static closure changed while being read: {item['path']}")
                _assert_revision_file(root, revision, item["path"], data, item["mode"])
            members = [member for member, source in source_paths.items()
                       if any(item["path"] == source for item in closure["files"])]
            supported = bool(closure["supported"])
            closure_report[test_id] = {"supported": supported,
                                       "unsupported": closure["unsupported"],
                                       "closure_sha256": dc.digest(closure["files"])}
            tests[test_id] = {"test_id": test_id, "supported": supported,
                              "files": closure["files"], "package_members": sorted(members),
                              "pre_inputs": {}}

    snapshot = {"schema": dc.SCHEMA, "revision": revision,
                "suite_sha256": suite_sha, "profile_sha256": profile_sha,
                "uv_lock_sha256": lock_info["uv_lock_sha256"],
                "build_lock_sha256": lock_info["build_lock_sha256"],
                "dependency_artifacts": lock_info["dependency_artifacts"],
                "wheel": wheel_manifest, "tests": tests}
    provenance = {"schema": SCHEMA, "scope": "local-synthetic-only",
                  "source_revision": revision, "collection_report_sha256": sha256(
                      (output_dir / "capture" / "collection-report.json").read_bytes()),
                  "collection": {"network_isolation_mode": capture["network_isolation_mode"],
                                 "network_namespace": capture["network_namespace"],
                                 "network_interfaces": capture["network_interfaces"],
                                 "network_routes": capture["network_routes"],
                                 "network_namespace_isolated": capture["network_namespace_isolated"]},
                  "collection_trace_sha256": capture["artifacts"]["trace_sha256"],
                  "collected_test_ids": len(nodeids), "suite_sha256": suite_sha,
                  "profile_sha256": profile_sha, "profile": profile,
                  "project_wheel_filename": wheel_filename,
                  "project_wheel_sha256": sha256(wheel_raw),
                  "project_wheel_member_count": len(wheel_members),
                  "test_static_closures": closure_report,
                  "project_wheel_record_and_materialized_bytes": "PASS",
                  "materialization_scope": "exact ZIP member extraction; no pip installer or project code executed",
                  "dependency_lock_sha256": lock_info["dependency_lock_sha256"],
                  "dependency_artifacts": lock_info["dependency_artifacts"],
                  "input_snapshot_sha256": dc.digest(snapshot),
                  "trace_completeness": "UNVERIFIED",
                  "prediction_eligible": False,
                  "blocking_gaps": ["runtime-trace completeness and per-test attribution are not proven",
                                    "synthetic package builder is not a general PEP 517 build frontend",
                                    "generated metadata binding records its builder and pyproject, not a reproducible external build"]}
    with cost.measure("closure"):
        provenance["input_snapshot_sha256"] = dc.digest(snapshot)
    with cost.measure("serialization"):
        _assert_clean_revision(root, revision)
        (output_dir / "decision-input.json").write_bytes(canonical(snapshot) + b"\n")
        (output_dir / "input-provenance.json").write_text(
            json.dumps(provenance, ensure_ascii=False, sort_keys=True, indent=2) + "\n", encoding="utf-8")
    cost_report = cost.report()
    CostRecorder.write(output_dir / "cost-observations.json", cost_report)
    provenance["cost_observations"] = cost_report
    provenance["cost_observations_file_sha256"] = sha256(
        (output_dir / "cost-observations.json").read_bytes())
    return provenance


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("project_root", type=Path)
    parser.add_argument("output_dir", type=Path)
    parser.add_argument("--pytest", default="pytest")
    parser.add_argument("--strace", default="strace")
    parser.add_argument("--bwrap", default="bwrap")
    args = parser.parse_args()
    try:
        result = build_input(args.project_root, args.output_dir, pytest_bin=args.pytest,
                             strace_bin=args.strace, bwrap_bin=args.bwrap)
    except (OSError, ValueError, KeyError, TypeError, subprocess.SubprocessError) as error:
        print(f"UNVERIFIABLE: {error}", file=sys.stderr)
        return 2
    print(json.dumps(result, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
