"""Fail-closed predictive per-test closure packet engine.

This module consumes already collected, content-addressed manifests. It does not
collect candidate data or run tests. Child validation data is accepted only by
the separate validate_prediction function, after a prediction packet is sealed.
"""
from __future__ import annotations

import argparse
import ast
import hashlib
import json
import math
import os
import re
import sys
import unicodedata
from pathlib import Path
from typing import Any

SCHEMA = "CIR-01-DC-001/decision-input-v1"
PACKET_SCHEMA = "CIR-01-DC-001/prediction-v1"
VALIDATION_SCHEMA = "CIR-01-DC-001/validation-v2"
LEGACY_VALIDATION_SCHEMA = "CIR-01-DC-001/validation-v1"
VALIDATION_REPETITIONS = 3
HEX256 = re.compile(r"[0-9a-f]{64}\Z")
HEX40 = re.compile(r"[0-9a-f]{40}\Z")
GLOBAL_KEYS = ("suite_sha256", "profile_sha256", "uv_lock_sha256",
               "build_lock_sha256")
TERMINAL = {"PASSED", "FAILED", "SKIPPED", "XFAILED", "XPASSED"}
TRACE_STATES = {"PINNED", "BLOCKED", "OBSERVED", "UNKNOWN"}
COST_KEYS = (
    "setup", "checkout", "verification", "collection", "static_resolution",
    "lock_resolution", "child_build", "wheel_mapping", "parent_trace_capture",
    "trace_processing", "closure", "serialization",
)
# Static analysis supports only a narrow, declared import subset. Imports that can
# expose runtime state, and imports outside this allowlist/local source tree, make
# the pre-child closure UNVERIFIABLE. This is intentionally conservative.
RUNTIME_IMPORT_ROOTS = {
    "builtins", "ctypes", "datetime", "http", "importlib", "multiprocessing",
    "os", "platform", "random", "requests", "secrets", "socket", "subprocess",
    "time", "urllib", "uuid", "httpx",
}
PURE_IMPORT_ROOTS = {
    "_pytest", "abc", "collections", "dataclasses", "enum", "functools",
    "hashlib", "itertools", "json", "math", "operator", "pytest", "re",
    "pathlib", "statistics", "string", "typing",
}


def fail(message: str) -> None:
    raise ValueError(message)


def _unique_pairs(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
    out: dict[str, Any] = {}
    for key, value in pairs:
        if key in out:
            fail(f"duplicate JSON key: {key}")
        out[key] = value
    return out


def load_json(path: Path) -> dict[str, Any]:
    value = json.loads(path.read_text(encoding="utf-8"), object_pairs_hook=_unique_pairs,
                       parse_constant=lambda value: fail(f"non-finite JSON number: {value}"))
    if type(value) is not dict:
        fail("top-level input must be an object")
    return value


def canonical_bytes(value: Any) -> bytes:
    def check(v: Any) -> None:
        if isinstance(v, str):
            if unicodedata.normalize("NFC", v) != v:
                fail("non-NFC string")
        elif isinstance(v, float):
            if not math.isfinite(v):
                fail("non-finite number")
        elif isinstance(v, list):
            for item in v:
                check(item)
        elif isinstance(v, dict):
            for key, item in v.items():
                if type(key) is not str:
                    fail("non-string object key")
                check(key)
                check(item)
        elif v is not None and type(v) not in (bool, int):
            fail(f"unsupported JSON value: {type(v).__name__}")
    check(value)
    return json.dumps(value, ensure_ascii=False, sort_keys=True,
                      separators=(",", ":"), allow_nan=False).encode("utf-8")


def digest(value: Any) -> str:
    return hashlib.sha256(canonical_bytes(value)).hexdigest()


def write_sealed_packet_once(path: Path, packet: dict[str, Any]) -> None:
    """Create the canonical decision packet without replacing an earlier seal.

    The digest detects later modification; exclusive creation prevents a second
    decision invocation from silently replacing the first packet at that path.
    This is an integrity guard, not an OS-level immutable-storage guarantee.
    """
    data = canonical_bytes(packet) + b"\n"
    fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    try:
        with os.fdopen(fd, "wb") as stream:
            stream.write(data)
            stream.flush()
            os.fsync(stream.fileno())
    except Exception:
        # Keep a partial file as a failed seal. A later invocation must choose a
        # new path after inspecting/removing it explicitly; never overwrite it.
        raise


def _hash(value: Any, label: str) -> str:
    if type(value) is not str or not HEX256.fullmatch(value):
        fail(f"invalid SHA-256: {label}")
    return value


def _revision(value: Any, label: str) -> str:
    if type(value) is not str or not HEX40.fullmatch(value):
        fail(f"invalid commit SHA: {label}")
    return value


def _result_runs(value: Any, label: str) -> tuple[str | None, str | None]:
    """Return a stable three-run terminal status, or a specific gap reason."""
    if type(value) is not list:
        return None, f"{label} repetitions missing"
    if len(value) != VALIDATION_REPETITIONS:
        return None, f"{label} repetitions incomplete"
    statuses = []
    for index, run in enumerate(value, start=1):
        if type(run) is not dict or set(run) != {"run", "status", "result_sha256"}:
            return None, f"{label} repetition record malformed"
        if (type(run["run"]) is not int or run["run"] != index
                or type(run["status"]) is not str or run["status"] not in TERMINAL):
            return None, f"{label} repetition record incomplete"
        if type(run["result_sha256"]) is not str or not HEX256.fullmatch(run["result_sha256"]):
            return None, f"{label} repetition digest invalid"
        statuses.append(run["status"])
    if len(set(statuses)) != 1:
        return None, f"{label} repetitions unstable"
    return statuses[0], None


def _safe_path(value: Any, label: str) -> str:
    if type(value) is not str or not value or value.startswith("/") or "\\" in value:
        fail(f"unsafe path: {label}")
    parts = value.split("/")
    if any(part in ("", ".", "..") for part in parts):
        fail(f"unsafe path: {label}")
    if unicodedata.normalize("NFC", value) != value:
        fail(f"non-NFC path: {label}")
    return value


def static_closure(root: Path, test_path: str,
                   config_paths: tuple[str, ...] = ("pyproject.toml", "pytest.ini", "tox.ini", "setup.cfg", "setup.py"),
                   source_roots: tuple[str, ...] = (".", "src", "tests")) -> dict[str, Any]:
    """Resolve a conservative Python source closure for synthetic/approved inputs.

    Local imports and the initializers of their regular-package ancestors,
    ancestors' conftest.py files and named configuration files are included.
    Dynamic imports and computed pytest plugin declarations are reported
    unsupported; this helper does not execute collection code.
    """
    root = root.resolve(strict=True)
    roots = []
    for source_root in source_roots:
        source_root = "." if source_root == "." else _safe_path(source_root, "source root")
        candidate = root if source_root == "." else root / source_root
        if candidate.exists() and candidate.is_dir():
            roots.append(candidate.resolve())
    if not roots:
        fail("no existing Python source roots")
    test_rel = _safe_path(test_path, "test source")
    start = root / test_rel
    if start.is_symlink() or not start.is_file():
        fail(f"missing or unsafe test source: {test_rel}")
    pending = [start]
    included: dict[str, dict[str, Any]] = {}
    unsupported: list[str] = []

    def add(path: Path) -> None:
        try:
            lexical = path.relative_to(root)
        except ValueError:
            fail(f"dependency outside source root: {path}")
        cursor = root
        for component in lexical.parts:
            cursor = cursor / component
            if cursor.is_symlink():
                fail(f"symlink dependency is unsupported: {cursor.relative_to(root)}")
        try:
            resolved = path.resolve(strict=True)
            relative = resolved.relative_to(root).as_posix()
        except (OSError, ValueError):
            fail(f"local import escapes or is missing: {path}")
        if path.is_symlink() or not resolved.is_file():
            fail(f"unsafe or non-file dependency: {relative}")
        relative = _safe_path(relative, "resolved dependency")
        if relative in included:
            return
        data = resolved.read_bytes()
        mode = 0o100755 if resolved.stat().st_mode & 0o111 else 0o100644
        included[relative] = {"path": relative, "mode": mode,
                              "sha256": hashlib.sha256(data).hexdigest()}
        if relative.endswith(".py"):
            pending.append(resolved)

    # Config is shared input. Missing optional configs are allowed; present ones are pinned.
    for config in config_paths:
        config_rel = _safe_path(config, "config path")
        config_file = root / config_rel
        if config_file.exists():
            add(config_file)
    # All applicable conftest files are conservative shared setup dependencies.
    for directory in (start.parent, *start.parent.parents):
        if directory == root.parent:
            break
        if not directory.is_relative_to(root):
            break
        conftest = directory / "conftest.py"
        if conftest.exists():
            add(conftest)
        if directory == root:
            break
    add(start)

    def module_name(path: Path) -> tuple[str, bool]:
        source_root = next((base for base in sorted(roots, key=lambda x: len(x.parts), reverse=True)
                            if path.is_relative_to(base)), None)
        if source_root is None:
            return "", False
        rel = path.relative_to(source_root)
        if rel.name == "__init__.py":
            return ".".join(rel.parent.parts), True
        return ".".join(rel.with_suffix("").parts), False

    def locate(name: str) -> Path | None:
        if not name:
            return None
        rel = Path(*name.split("."))
        for source_root in roots:
            for candidate in (source_root / rel.with_suffix(".py"), source_root / rel / "__init__.py"):
                if candidate.exists():
                    return candidate
        return None

    def add_import(path: Path) -> None:
        """Bind a local module and every regular-package initializer it executes."""
        add(path)
        source_root = next((base for base in sorted(roots, key=lambda x: len(x.parts), reverse=True)
                            if path.is_relative_to(base)), None)
        if source_root is None:
            unsupported.append(f"unresolved-source-root:{path}")
            return
        ancestors = []
        directory = path.parent
        while directory != source_root and directory.is_relative_to(source_root):
            ancestors.append(directory)
            directory = directory.parent
        for package_dir in reversed(ancestors):
            initializer = package_dir / "__init__.py"
            if initializer.exists() or initializer.is_symlink():
                add(initializer)

    def call_name(node: ast.expr) -> str:
        if isinstance(node, ast.Name):
            return node.id
        if isinstance(node, ast.Attribute):
            prefix = call_name(node.value)
            return f"{prefix}.{node.attr}" if prefix else node.attr
        return ""

    processed: set[str] = set()
    while pending:
        source = pending.pop()
        rel = source.relative_to(root).as_posix()
        if rel in processed:
            continue
        processed.add(rel)
        try:
            tree = ast.parse(source.read_bytes(), filename=rel)
        except (SyntaxError, UnicodeDecodeError) as error:
            unsupported.append(f"parse:{rel}:{type(error).__name__}")
            continue
        modname, is_package = module_name(source)
        package = modname if is_package else modname.rpartition(".")[0]
        # Do not silently assume that an unresolved third-party/stdlib import is
        # pure. Runtime-sensitive modules are rejected even when only imported via
        # an alias; unresolved modules outside the explicit subset are unknown.
        for imported in ast.walk(tree):
            module = None
            if isinstance(imported, ast.Import):
                module = [alias.name for alias in imported.names]
            elif isinstance(imported, ast.ImportFrom):
                # Relative imports are resolved against the local package below.
                # Treating their module token as an external top-level import
                # incorrectly rejects routine forms such as `from .value import x`.
                module = [] if imported.level else [imported.module or ""]
            if module is not None:
                for imported_name in module:
                    root_name = imported_name.split(".", 1)[0]
                    if root_name in RUNTIME_IMPORT_ROOTS:
                        unsupported.append(f"unbound-runtime-module:{root_name}:{rel}:{imported.lineno}")
                    elif (root_name not in PURE_IMPORT_ROOTS
                          and locate(imported_name) is None
                          and locate(root_name) is None):
                        unsupported.append(f"unbound-external-import:{imported_name}:{rel}:{imported.lineno}")
        for node in ast.walk(tree):
            if isinstance(node, ast.Call):
                fn = node.func
                called = call_name(fn)
                if ((isinstance(fn, ast.Name) and fn.id in {
                        "__import__", "eval", "exec", "compile", "getattr", "setattr",
                        "delattr", "globals", "locals", "vars", "input"})
                    or (isinstance(fn, ast.Attribute) and fn.attr in {"import_module", "entry_points"})):
                    unsupported.append(f"dynamic:{rel}:{node.lineno}")
                if (called in {"open", "io.open", "os.open", "os.listdir", "os.scandir",
                               "subprocess.run", "subprocess.Popen", "os.system",
                               "socket.create_connection", "socket.socket", "time.time",
                               "time.monotonic", "random.random", "random.randrange",
                               "secrets.token_bytes", "uuid.uuid4", "os.getenv"}
                    or called.startswith(("pathlib.Path.read", "pathlib.Path.open",
                                          "importlib.resources."))):
                    unsupported.append(f"unbound-runtime-input:{called}:{rel}:{node.lineno}")
                if called in {"os.environ.get", "os.environ.__getitem__"}:
                    unsupported.append(f"unbound-environment:{rel}:{node.lineno}")
                if isinstance(fn, ast.Attribute) and fn.attr in {
                        "read_text", "read_bytes", "open", "iterdir", "glob", "rglob",
                        "exists", "is_file", "is_dir", "is_symlink", "stat", "lstat",
                        "resolve", "absolute", "samefile", "readlink", "walk"}:
                    unsupported.append(f"unbound-file-input:{rel}:{node.lineno}")
            if isinstance(node, ast.Attribute) and node.attr == "environ":
                unsupported.append(f"unbound-environment:{rel}:{node.lineno}")
            if isinstance(node, ast.Import):
                names = [alias.name for alias in node.names]
            elif isinstance(node, ast.ImportFrom):
                if node.level:
                    base_parts = package.split(".") if package else []
                    if node.level > len(base_parts) + 1:
                        unsupported.append(f"relative-import:{rel}:{node.lineno}")
                        continue
                    base_parts = base_parts[:len(base_parts) - node.level + 1]
                    if node.module:
                        base_parts.extend(node.module.split("."))
                    base = ".".join(base_parts)
                else:
                    base = node.module or ""
                names = [base] if base else []
                names.extend((base + "." if base else "") + alias.name
                             for alias in node.names if alias.name != "*")
                if any(alias.name == "*" for alias in node.names) and base:
                    names = [base]
            else:
                continue
            for name in names:
                candidate = locate(name)
                if candidate is not None:
                    add_import(candidate)
            if isinstance(node, ast.ImportFrom) and any(alias.name == "*" for alias in node.names):
                target = locate(base)
                if target is not None and target.name == "__init__.py":
                    for child in sorted(target.parent.glob("*.py")):
                        add(child)
        # A nonliteral pytest_plugins declaration is not safe to approximate.
        for node in ast.walk(tree):
            if isinstance(node, (ast.Assign, ast.AnnAssign)):
                targets = node.targets if isinstance(node, ast.Assign) else [node.target]
                if any(isinstance(t, ast.Name) and t.id == "pytest_plugins" for t in targets):
                    value = node.value
                    if isinstance(value, ast.Constant) and isinstance(value.value, str):
                        plugin_names = [value.value]
                    elif isinstance(value, (ast.List, ast.Tuple)) and all(
                            isinstance(x, ast.Constant) and isinstance(x.value, str) for x in value.elts):
                        plugin_names = [x.value for x in value.elts]
                    else:
                        unsupported.append(f"dynamic-pytest-plugins:{rel}:{node.lineno}")
                        continue
                    for plugin in plugin_names:
                        plugin_path = locate(plugin)
                        if plugin_path is not None:
                            add_import(plugin_path)
                        else:
                            unsupported.append(f"unresolved-plugin:{plugin}:{rel}:{node.lineno}")

    return {"files": sorted(included.values(), key=lambda x: x["path"].encode("utf-8")),
            "supported": not unsupported, "unsupported": sorted(set(unsupported))}


def _input_bundle(data: Any, label: str) -> dict[str, dict[str, str]]:
    if type(data) is not dict:
        fail(f"{label} must be an object")
    result: dict[str, dict[str, str]] = {}
    for name, item in data.items():
        _safe_path(name, f"{label} key")
        if type(item) is not dict or item.get("state") not in TRACE_STATES:
            fail(f"invalid dependency classification: {name}")
        state = item["state"]
        if state == "PINNED":
            result[name] = {"state": state, "sha256": _hash(item.get("sha256"), name)}
        elif state == "BLOCKED":
            result[name] = {"state": state,
                            "policy_sha256": _hash(item.get("policy_sha256"), name)}
        else:
            result[name] = {"state": state}
    return result


def _file_list(value: Any, label: str) -> list[dict[str, Any]]:
    if type(value) is not list:
        fail(f"{label} must be an array")
    out = []
    seen = set()
    for item in value:
        if type(item) is not dict or set(item) != {"path", "mode", "sha256"}:
            fail(f"invalid content entry in {label}")
        path = _safe_path(item["path"], label)
        if path in seen:
            fail(f"duplicate path in {label}: {path}")
        seen.add(path)
        if type(item["mode"]) is not int or item["mode"] not in (0o100644, 0o100755, 0o120000):
            fail(f"unsupported mode in {label}: {path}")
        out.append({"path": path, "mode": item["mode"],
                    "sha256": _hash(item["sha256"], path)})
    return sorted(out, key=lambda x: x["path"].encode("utf-8"))


def _wheel_manifest(wheel: Any) -> dict[str, dict[str, Any]]:
    if type(wheel) is not dict or set(wheel) != {
            "artifact_sha256", "inventory_complete", "members", "manifest_sha256"}:
        fail("invalid wheel provenance object")
    _hash(wheel["artifact_sha256"], "wheel artifact")
    if wheel["inventory_complete"] is not True:
        fail("wheel member inventory is incomplete")
    if type(wheel["members"]) is not list:
        fail("wheel members must be an array")
    members: dict[str, dict[str, Any]] = {}
    for item in wheel["members"]:
        if type(item) is not dict:
            fail("wheel member must be an object")
        member = _safe_path(item.get("path"), "wheel member")
        if member in members:
            fail(f"duplicate wheel member: {member}")
        source = item.get("source_path")
        generated = item.get("generated")
        expected_fields = {"path", "wheel_member_sha256", "installed_sha256"}
        if type(source) is str:
            expected_fields |= {"source_path", "source_sha256"}
        elif type(generated) is dict:
            expected_fields.add("generated")
        if set(item) != expected_fields:
            fail(f"unknown or missing wheel member fields: {member}")
        wheel_sha = _hash(item.get("wheel_member_sha256"), member + " wheel bytes")
        installed_sha = _hash(item.get("installed_sha256"), member + " installed bytes")
        if wheel_sha != installed_sha:
            fail(f"wheel/installed member byte mismatch: {member}")
        entry = {"path": member, "sha256": installed_sha}
        if (type(source) is str) == (type(generated) is dict):
            fail(f"wheel member needs exactly one source or generator: {member}")
        if type(source) is str:
            entry["source_path"] = _safe_path(source, "wheel source")
            entry["source_sha256"] = _hash(item.get("source_sha256"), member + " source bytes")
        else:
            if set(generated) != {"producer", "inputs"} or type(generated["producer"]) is not str or not generated["producer"]:
                fail(f"invalid generated member provenance: {member}")
            if type(generated["inputs"]) is not list or not generated["inputs"]:
                fail(f"generated member requires pinned producer inputs: {member}")
            if any(type(p) is not dict or set(p) != {"path", "sha256"} for p in generated["inputs"]):
                fail(f"invalid generated input record: {member}")
            entry["generated"] = {
                "producer": generated["producer"],
                "inputs": sorted(({
                    "path": _safe_path(p["path"], "generated input"),
                    "sha256": _hash(p["sha256"], "generated input"),
                } for p in generated["inputs"]), key=lambda x: x["path"].encode("utf-8")),
            }
        members[member] = entry
    if not members:
        fail("empty wheel member manifest")
    manifest_body = {"artifact_sha256": wheel["artifact_sha256"],
                     "inventory_complete": wheel["inventory_complete"],
                     "members": wheel["members"]}
    if _hash(wheel["manifest_sha256"], "wheel member manifest") != digest(manifest_body):
        fail("wheel member manifest digest mismatch")
    return members


def _package_content(snapshot: dict[str, Any], test: dict[str, Any], label: str) -> list[dict[str, str]]:
    wheel = _wheel_manifest(snapshot.get("wheel"))
    files = {item["path"]: item for item in _file_list(test.get("files"), label + " files")}
    refs = test.get("package_members")
    if type(refs) is not list:
        fail(f"{label}: package_members must be an array")
    if len(set(refs)) != len(refs):
        fail(f"{label}: duplicate package member")
    out = []
    for ref in refs:
        ref = _safe_path(ref, label)
        if ref not in wheel:
            fail(f"{label}: unmapped package member: {ref}")
        item = wheel[ref]
        if "source_path" in item:
            source = files.get(item["source_path"])
            if source is None or source["sha256"] != item["source_sha256"]:
                fail(f"{label}: wheel source mapping not bound in test closure: {ref}")
        else:
            for producer_input in item["generated"]["inputs"]:
                source = files.get(producer_input["path"])
                if source is None or source["sha256"] != producer_input["sha256"]:
                    fail(f"{label}: generated wheel input not bound in test closure: {ref}")
        out.append({"path": ref, "sha256": item["sha256"]})
    return sorted(out, key=lambda x: x["path"].encode("utf-8"))


def _global_inputs(snapshot: dict[str, Any]) -> dict[str, str]:
    result = {}
    for key in GLOBAL_KEYS:
        result[key] = _hash(snapshot.get(key), key)
    deps = snapshot.get("dependency_artifacts")
    if type(deps) is not dict:
        fail("dependency_artifacts must be an object")
    result["dependency_artifacts"] = {}
    for name, sha in deps.items():
        _safe_path(name, "dependency artifact name")
        result["dependency_artifacts"][name] = _hash(sha, name)
    return result


def _trace_for_test(parent: dict[str, Any], test_id: str) -> dict[str, dict[str, str]]:
    trace = parent.get("trace")
    if type(trace) is not dict or trace.get("coverage") != "complete":
        fail("parent trace coverage is incomplete")
    _hash(trace.get("sha256"), "parent trace")
    _hash(trace.get("policy_sha256"), "trace policy")
    tests = trace.get("tests")
    if type(tests) is not dict or test_id not in tests:
        fail(f"missing parent test trace: {test_id}")
    inputs = _input_bundle(tests[test_id], f"parent trace {test_id}")
    if any(item["state"] in ("OBSERVED", "UNKNOWN") for item in inputs.values()):
        fail(f"parent trace contains unbound dependency: {test_id}")
    return inputs


def _fingerprint(snapshot: dict[str, Any], test: dict[str, Any],
                 dynamic: dict[str, dict[str, str]]) -> str:
    files = _file_list(test.get("files"), "test files")
    package = _package_content(snapshot, test, "test package")
    local_inputs = _input_bundle(test.get("pre_inputs", {}), "pre_inputs")
    if any(x["state"] in ("OBSERVED", "UNKNOWN") for x in local_inputs.values()):
        fail("pre-child inputs contain OBSERVED or UNKNOWN dependency")
    content = {
        "test_id": test["test_id"],
        "files": files,
        "package_members": package,
        "dynamic_inputs": dynamic,
        "pre_inputs": local_inputs,
        "global": _global_inputs(snapshot),
    }
    return digest({"domain": "CIR-01-DC-001/test-fingerprint/v1", "content": content})


def validate_decision_input(parent: dict[str, Any], child: dict[str, Any]) -> None:
    if parent.get("schema") != SCHEMA or child.get("schema") != SCHEMA:
        fail("unsupported decision input schema")
    shared_top = {"schema", "revision", *GLOBAL_KEYS, "dependency_artifacts", "wheel", "tests"}
    if set(child) != shared_top:
        fail("child input contains unknown fields or post-decision data")
    if set(parent) != shared_top | {"evidence", "trace"}:
        fail("parent evidence input contains unknown fields")
    _revision(parent.get("revision"), "parent revision")
    _revision(child.get("revision"), "child revision")
    if parent["revision"] == child["revision"]:
        fail("parent and child revision must differ")
    for item, label in ((parent, "parent"), (child, "child")):
        _global_inputs(item)
        _wheel_manifest(item.get("wheel"))
        tests = item.get("tests")
        if type(tests) is not dict or not tests:
            fail(f"{label} tests must be a non-empty object")
        for test_id, test in tests.items():
            if type(test_id) is not str or not test_id or type(test) is not dict:
                fail(f"invalid {label} test entry")
            if test.get("test_id") != test_id:
                fail(f"test ID mismatch: {test_id}")
            expected_test_fields = {"test_id", "supported", "files", "package_members", "pre_inputs"}
            if label == "parent":
                expected_test_fields |= {"complete", "status", "node_id", "result_sha256"}
            allowed_test_fields = {frozenset(expected_test_fields)}
            if label == "parent":
                allowed_test_fields.add(frozenset(expected_test_fields | {"result_runs"}))
            if frozenset(test) not in allowed_test_fields:
                fail(f"unknown or missing {label} test fields: {test_id}")
            if type(test.get("supported")) is not bool:
                fail(f"missing static-analysis status: {test_id}")
            _file_list(test.get("files"), f"{label} {test_id} files")
            _package_content(item, test, f"{label} {test_id}")
            _input_bundle(test.get("pre_inputs", {}), f"{label} {test_id} pre_inputs")
            if label == "parent" and "result_runs" in test:
                if type(test["result_runs"]) is not list:
                    fail(f"parent result runs must be an array: {test_id}")
                if _hash(test.get("result_sha256"), "prior result") != digest(test["result_runs"]):
                    fail(f"parent result-run digest mismatch: {test_id}")
                # Validate records without requiring stability for a decision.
                # Stability is an independent empirical-evaluation property.
                for run in test["result_runs"]:
                    if (type(run) is not dict
                            or set(run) != {"run", "status", "result_sha256"}
                            or type(run.get("run")) is not int
                            or run.get("status") not in TERMINAL):
                        fail(f"malformed parent result repetition: {test_id}")
                    _hash(run.get("result_sha256"), f"parent result repetition {test_id}")
    if type(parent.get("evidence")) is not dict or type(parent["evidence"].get("complete")) is not bool:
        fail("invalid prior evidence record")
    if not parent["evidence"]["complete"]:
        fail("prior evidence is incomplete")
    _hash(parent["evidence"].get("sha256"), "prior evidence")
    trace = parent.get("trace")
    if type(trace) is not dict or trace.get("coverage") != "complete":
        fail("parent trace coverage is incomplete")
    _hash(trace.get("sha256"), "parent trace")
    _hash(trace.get("policy_sha256"), "trace policy")


def predict(parent: dict[str, Any], child: dict[str, Any]) -> dict[str, Any]:
    """Create a deterministic prediction from parent evidence and child pre-run data only."""
    try:
        validate_decision_input(parent, child)
    except (ValueError, KeyError, TypeError) as error:
        tests = child.get("tests", {}) if type(child) is dict else {}
        if type(tests) is not dict or not tests or any(type(k) is not str for k in tests):
            raise
        parent_digest = digest(parent)
        child_digest = digest(child)
        decisions = {test_id: {"decision": "UNVERIFIABLE", "reason": str(error)}
                     for test_id in sorted(tests, key=lambda x: x.encode("utf-8"))}
        payload = {
            "schema": PACKET_SCHEMA,
            "parent_revision": parent.get("revision"),
            "child_revision": child.get("revision"),
            "parent_input_sha256": parent_digest,
            "child_input_sha256": child_digest,
            "decisions": decisions,
        }
        return {**payload, "packet_sha256": digest(payload)}
    parent_digest, child_digest = digest(parent), digest(child)
    decisions: dict[str, dict[str, Any]] = {}
    ptests, ctests = parent["tests"], child["tests"]
    for test_id in sorted(ctests, key=lambda x: x.encode("utf-8")):
        current = ctests[test_id]
        previous = ptests.get(test_id)
        if previous is None:
            decisions[test_id] = {"decision": "RERUN", "reason": "no prior test evidence"}
            continue
        try:
            if current.get("supported") is not True:
                fail("child static analysis unsupported")
            if previous.get("supported") is not True:
                fail("parent static analysis unsupported")
            if previous.get("complete") is not True:
                fail("prior test evidence incomplete")
            if previous.get("status") not in TERMINAL:
                fail("invalid prior terminal status")
            _hash(previous.get("result_sha256"), "prior result")
            if previous.get("node_id") != test_id:
                fail("prior test node ID mismatch")
            dynamic = _trace_for_test(parent, test_id)
            current_pre = _input_bundle(current.get("pre_inputs", {}), "child pre_inputs")
            # Every prior dynamic dependency must be accounted for before child execution.
            for name, value in dynamic.items():
                if name not in current_pre:
                    fail(f"child pre-analysis omitted parent dependency: {name}")
                if current_pre[name] != value:
                    decisions[test_id] = {"decision": "RERUN",
                                          "reason": f"dynamic input changed: {name}"}
                    break
            else:
                parent_fp = _fingerprint(parent, previous, dynamic)
                child_fp = _fingerprint(child, current, dynamic)
                if parent_fp != child_fp:
                    decisions[test_id] = {"decision": "RERUN", "reason": "fingerprint changed",
                                          "parent_fingerprint": parent_fp,
                                          "child_fingerprint": child_fp}
                else:
                    reuse_decision = {
                        "decision": "REUSE",
                        "reason": "complete matching pre-run fingerprint",
                        "fingerprint": child_fp,
                        "prior_status": previous["status"],
                        "dynamic_inputs": dynamic,
                    }
                    if "result_runs" in previous:
                        # The parent run records are already covered by
                        # parent_input_sha256. Carry them into the sealed packet
                        # so post-decision empirical evaluation can test parent
                        # stability without reopening or changing the prediction.
                        reuse_decision["prior_result_runs"] = previous["result_runs"]
                    decisions[test_id] = reuse_decision
        except (ValueError, KeyError, TypeError) as error:
            decisions[test_id] = {"decision": "UNVERIFIABLE", "reason": str(error)}
    payload = {
        "schema": PACKET_SCHEMA,
        "parent_revision": parent["revision"],
        "child_revision": child["revision"],
        "parent_input_sha256": parent_digest,
        "child_input_sha256": child_digest,
        "decisions": decisions,
    }
    return {**payload, "packet_sha256": digest(payload)}


def validate_prediction(packet: dict[str, Any], child_validation: dict[str, Any]) -> dict[str, Any]:
    """Evaluate validity and empirical outcomes as independent post-seal axes."""
    validation_schema = child_validation.get("schema")
    if (packet.get("schema") != PACKET_SCHEMA
            or validation_schema not in {VALIDATION_SCHEMA, LEGACY_VALIDATION_SCHEMA}):
        fail("unsupported validation packet schema")
    body = {k: v for k, v in packet.items() if k != "packet_sha256"}
    if _hash(packet.get("packet_sha256"), "prediction packet") != digest(body):
        fail("prediction packet digest mismatch")
    if child_validation.get("child_revision") != packet.get("child_revision"):
        fail("child validation revision mismatch")
    verdicts = {}
    observations = child_validation.get("tests")
    if type(observations) is not dict:
        fail("validation tests must be an object")
    for test_id, prediction in packet["decisions"].items():
        if prediction["decision"] != "REUSE":
            continue
        observed = observations.get(test_id)
        # Axis 1: did post-decision trace evidence validate the sealed closure?
        trace_runs = []
        if type(observed) is dict:
            if validation_schema == LEGACY_VALIDATION_SCHEMA:
                # Legacy one-run packets remain readable, but cannot establish
                # three-run empirical stability.
                trace_runs = [{"run": 1,
                               "trace_coverage": observed.get("trace_coverage"),
                               "inputs": observed.get("inputs")}]
            elif type(observed.get("trace_runs")) is list:
                trace_runs = observed["trace_runs"]

        trace_incomplete = len(trace_runs) != VALIDATION_REPETITIONS
        trace_mismatch = False
        expected = prediction.get("dynamic_inputs", {})
        for index, trace_run in enumerate(trace_runs, start=1):
            if (type(trace_run) is not dict
                    or set(trace_run) != {"run", "trace_coverage", "inputs"}
                    or type(trace_run.get("run")) is not int
                    or trace_run.get("run") != index
                    or trace_run.get("trace_coverage") != "complete"):
                trace_incomplete = True
                continue
            try:
                actual = _input_bundle(trace_run.get("inputs"),
                                       f"child validation trace {test_id} run {index}")
            except (ValueError, KeyError, TypeError):
                trace_incomplete = True
                continue
            if actual != expected:
                trace_mismatch = True

        if trace_mismatch:
            validity, validity_reason = "INVALID", "child trace differs from sealed dependency set"
        elif trace_incomplete:
            validity, validity_reason = "UNVERIFIABLE", "child validation trace repetitions missing or incomplete"
        else:
            validity, validity_reason = "VALID", None

        # Axis 2: do stable parent and child terminal outcomes agree? This is
        # evaluated even when Axis 1 is INVALID or UNVERIFIABLE.
        parent_status, parent_result_reason = _result_runs(
            prediction.get("prior_result_runs"), f"parent result for {test_id}")
        child_status, child_result_reason = _result_runs(
            observed.get("result_runs") if type(observed) is dict else None,
            f"child result for {test_id}")
        if parent_result_reason:
            empirical, empirical_reason = "UNVERIFIABLE", parent_result_reason
        elif child_result_reason:
            empirical, empirical_reason = "UNVERIFIABLE", child_result_reason
        elif parent_status != prediction.get("prior_status"):
            empirical, empirical_reason = "UNVERIFIABLE", "parent stable result conflicts with sealed prior status"
        elif child_status == parent_status:
            empirical, empirical_reason = "AGREEMENT", None
        else:
            empirical, empirical_reason = "FALSE_REUSE", None

        verdicts[test_id] = {
            "validity": validity,
            "validity_reason": validity_reason,
            "empirical": empirical,
            "empirical_reason": empirical_reason,
            "parent_stable_status": parent_status,
            "child_stable_status": child_status,
        }

    reuse_ids = {test_id for test_id, prediction in packet["decisions"].items()
                 if prediction.get("decision") == "REUSE"}
    validity_counts = {status: sum(v["validity"] == status for v in verdicts.values())
                       for status in ("VALID", "INVALID", "UNVERIFIABLE")}
    empirical_denominator = sum(v["empirical"] in {"AGREEMENT", "FALSE_REUSE"}
                                for v in verdicts.values())
    false_reuse_count = sum(v["empirical"] == "FALSE_REUSE" for v in verdicts.values())
    return {
        "schema": "CIR-01-DC-001/post-validation-v2",
        "prediction_packet_sha256": packet["packet_sha256"],
        "verdicts": verdicts,
        "summary": {
            "reuse_denominator": len(reuse_ids),
            "validity_counts": validity_counts,
            "invalid_reuse_count": validity_counts["INVALID"],
            "empirical_denominator": empirical_denominator,
            "empirical_agreement_count": sum(v["empirical"] == "AGREEMENT" for v in verdicts.values()),
            "false_reuse_count": false_reuse_count,
            "false_reuse_rate": (false_reuse_count / empirical_denominator
                                  if empirical_denominator else None),
            "empirical_unverifiable_count": sum(v["empirical"] == "UNVERIFIABLE"
                                                 for v in verdicts.values()),
        },
    }


def summarize_cost(rows: list[dict[str, Any]],
                   predictions: dict[str, dict[str, Any]]) -> dict[str, Any]:
    """Aggregate costs only when each edge binds to its sealed prediction packet."""
    if type(rows) is not list or not rows:
        fail("cost ledger must contain rows")
    if type(predictions) is not dict:
        fail("predictions must map edge IDs to sealed packets")
    totals = {key: 0.0 for key in COST_KEYS}
    shared = full = validation = avoided = 0.0
    seen_edges: set[str] = set()
    for index, row in enumerate(rows):
        if type(row) is not dict or set(row) != set(COST_KEYS) | {
                "edge", "prediction_sha256", "shared_setup_allocated", "full_suite_seconds",
                "validation_seconds", "reused_test_seconds"}:
            fail(f"incomplete cost row {index}")
        edge = row["edge"]
        if type(edge) is not str or not edge:
            fail(f"invalid edge in cost row {index}")
        if edge in seen_edges:
            fail(f"duplicate edge in cost row {index}")
        seen_edges.add(edge)
        packet = predictions.get(edge)
        if type(packet) is not dict or packet.get("schema") != PACKET_SCHEMA:
            fail(f"missing prediction packet for edge {edge}")
        expected_edge = f"{packet.get('parent_revision')}..{packet.get('child_revision')}"
        if edge != expected_edge:
            fail(f"edge does not match prediction revisions for edge {edge}")
        packet_body = {k: v for k, v in packet.items() if k != "packet_sha256"}
        packet_sha = _hash(packet.get("packet_sha256"), f"prediction packet {edge}")
        if packet_sha != digest(packet_body) or row["prediction_sha256"] != packet_sha:
            fail(f"prediction packet binding mismatch for edge {edge}")
        decisions = packet.get("decisions")
        if type(decisions) is not dict or not decisions:
            fail(f"invalid prediction decisions for edge {edge}")
        expected_reuse = {test_id for test_id, decision in decisions.items()
                          if type(decision) is dict and decision.get("decision") == "REUSE"}
        if any(type(decision) is not dict or decision.get("decision") not in
               {"REUSE", "RERUN", "UNVERIFIABLE"} for decision in decisions.values()):
            fail(f"invalid prediction decision for edge {edge}")
        for key in (*COST_KEYS, "shared_setup_allocated", "full_suite_seconds", "validation_seconds"):
            value = row[key]
            if type(value) not in (int, float) or not math.isfinite(value) or value < 0:
                fail(f"invalid cost value {key} in row {index}")
        reused = row["reused_test_seconds"]
        if type(reused) is not dict or set(reused) != expected_reuse:
            fail(f"reused-test costs do not match sealed REUSE decisions for edge {edge}")
        for test_id, value in reused.items():
            if type(test_id) is not str or type(value) not in (int, float) or not math.isfinite(value) or value < 0:
                fail(f"invalid reused-test cost in row {index}")
            avoided += float(value)
        for key in COST_KEYS:
            totals[key] += float(row[key])
        shared += float(row["shared_setup_allocated"])
        full += float(row["full_suite_seconds"])
        validation += float(row["validation_seconds"])
    if set(predictions) != seen_edges:
        fail("prediction packet edges and cost ledger edges differ")
    decision = sum(totals.values()) + shared
    return {
        "edges": len(rows), "decision_cost_components_seconds": totals,
        "shared_setup_allocated_seconds": shared,
        "decision_cost_seconds": decision,
        "validation_cost_seconds": validation,
        "full_suite_cost_seconds": full,
        "gross_avoided_seconds": avoided,
        "net_estimated_saving_seconds": avoided - decision,
        "decision_to_full_suite_ratio": decision / full if full else None,
        "edge_denominator": len(rows),
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("parent", type=Path, help="sealed prior-evidence input JSON")
    parser.add_argument("child", type=Path, help="pre-child static input JSON")
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    try:
        packet = predict(load_json(args.parent), load_json(args.child))
        write_sealed_packet_once(args.output, packet)
        print(f"SEALED {packet['packet_sha256']}")
    except (ValueError, OSError, KeyError, TypeError) as error:
        print(f"UNVERIFIABLE: {error}", file=sys.stderr)
        raise SystemExit(2)


if __name__ == "__main__":
    main()
