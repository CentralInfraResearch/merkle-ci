"""Offline lock controls and an isolated Git fixture for provenance checks."""
import hashlib
import json
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
import check_core as core
from validate import validate


class DependencyTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name) / "topic"
        for name in (*core.FILES, core.LOCK):
            dest = self.root / name
            dest.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(ROOT / name, dest)
        self.path = self.root / core.LOCK
        self.lock = json.loads(self.path.read_text())
        self.name = core.FILES[0]

    def save(self):
        self.path.write_text(json.dumps(self.lock))

    def test_local(self):
        self.assertEqual(len(core.check(self.root)), 4)

    def test_header(self):
        for key, bad in (("commit", "main"), ("commit", "0" * 40),
                         ("repository", "other/core"), ("version", 2),
                         ("version", True), ("version", 1.0), ("extra", None)):
            with self.subTest(key=key, bad=bad):
                self.path.write_text(json.dumps({**self.lock, key: bad}))
                with self.assertRaises(ValueError):
                    core.check(self.root)
        del self.lock["commit"]
        self.save()
        with self.assertRaisesRegex(ValueError, "fields"):
            core.check(self.root)

    def test_duplicate_keys(self):
        for key in ("commit", self.name):
            with self.subTest(key=key):
                text = json.dumps(self.lock)
                token = json.dumps(key) + ":"
                self.path.write_text(text.replace(token, token + 'null,' + token))
                with self.assertRaisesRegex(ValueError, "duplicate key"):
                    core.check(self.root)

    def test_file_set(self):
        files = self.lock["files"]
        digest = files.pop(self.name)
        for name in (None, "/tmp/other", "../tools/validate.py", "tools/../tools/validate.py"):
            with self.subTest(name=name):
                if name:
                    files[name] = digest
                self.save()
                with self.assertRaisesRegex(ValueError, "file set"):
                    core.check(self.root)
                if name:
                    del files[name]
        files.update({self.name: digest, "extra": digest})
        self.save()
        with self.assertRaisesRegex(ValueError, "file set"):
            core.check(self.root)

    def test_malformed_digest(self):
        for bad in ("a" * 63, "g" * 64, "A" * 64, 42):
            with self.subTest(value=bad):
                self.lock["files"][self.name] = bad
                self.save()
                with self.assertRaisesRegex(ValueError, "SHA-256"):
                    core.check(self.root)

    def test_missing_files_and_tampering(self):
        for name in (*core.FILES, core.LOCK):
            with self.subTest(name=name):
                path = self.root / name
                original = path.read_bytes()
                path.unlink()
                with self.assertRaisesRegex(ValueError, "missing"):
                    core.check(self.root)
                if name != core.LOCK:
                    path.write_bytes(original + b" ")
                    with self.assertRaisesRegex(ValueError, "digest mismatch"):
                        core.check(self.root)
                path.write_bytes(original)

    def test_symlinks(self):
        for name in (self.name, "schemas", core.LOCK):
            with self.subTest(name=name):
                path = self.root / name
                target = path.rename(path.with_suffix(".other"))
                path.symlink_to(target, target_is_directory=target.is_dir())
                with self.assertRaisesRegex(ValueError, "unsafe"):
                    core.check(self.root)
                path.unlink()
                target.rename(path)

    def test_empty_claims(self):
        shutil.copyfile(ROOT / "research.json", self.root / "research.json")
        for folder in ("claims", "reviews", "evidence"):
            (self.root / folder).mkdir()
        with self.assertRaisesRegex(ValueError, "empty claim set"):
            validate(self.root)

    def test_cli_fails_closed(self):
        checker = self.root / "tools/check_core.py"
        shutil.copyfile(ROOT / "tools/check_core.py", checker)
        command = [sys.executable, "-IB", str(checker)]
        good = subprocess.run(command, capture_output=True, text=True)
        self.assertEqual(good.returncode, 0, good.stderr)
        missing = subprocess.run(command + ["--source", str(self.root / "absent")],
                                 capture_output=True, text=True)
        self.assertNotEqual(missing.returncode, 0)
        self.assertIn("FAIL:", missing.stderr)
        (self.root / self.name).write_bytes(b"changed")
        bad = subprocess.run(command, capture_output=True, text=True)
        self.assertNotEqual(bad.returncode, 0)
        self.assertIn("digest mismatch", bad.stderr)

    def test_source_controls(self):
        source = self.root.parent / "source"
        with self.assertRaises(FileNotFoundError):
            core.check(self.root, source)
        shutil.copytree(self.root, source)
        with self.assertRaisesRegex(ValueError, "checkout"):
            core.check(self.root, source)
        core.git(source, "init", "-q")
        with self.assertRaises(subprocess.CalledProcessError):
            core.check(self.root, source)
        core.git(source, "add", ".")
        core.git(source, "-c", "user.name=Fixture", "-c", "user.email=test@example.invalid",
                 "-c", "commit.gpgSign=false", "-c", "core.hooksPath=/dev/null",
                 "commit", "-qm", "synthetic")
        with self.assertRaisesRegex(ValueError, "HEAD"):
            core.check(self.root, source)
        # Substitute only the test pin. CI also checks the actual upstream.
        pin = core.git(source, "rev-parse", "HEAD").decode().strip()
        with patch.object(core, "PIN", pin):
            self.lock["commit"] = pin
            self.save()
            core.check(self.root, source)
            changed = (self.root / self.name).read_bytes() + b"# changed\n"
            (self.root / self.name).write_bytes(changed)
            self.lock["files"][self.name] = hashlib.sha256(changed).hexdigest()
            self.save()
            core.check(self.root)
            with self.assertRaisesRegex(ValueError, "upstream mismatch"):
                core.check(self.root, source)
            (source / self.name).write_bytes(changed)
            with self.assertRaisesRegex(ValueError, "upstream mismatch"):
                core.check(self.root, source)
            (source / self.name).unlink()
            with self.assertRaisesRegex(ValueError, "missing"):
                core.check(self.root, source)

    def pinned_fixture(self):
        source = self.root.parent / "upstream"
        shutil.copytree(self.root, source)
        core.git(source, "init", "-q")
        core.git(source, "add", ".")
        core.git(source, "-c", "user.name=Fixture", "-c", "user.email=test@example.invalid",
                 "-c", "commit.gpgSign=false", "-c", "core.hooksPath=/dev/null",
                 "commit", "-qm", "synthetic upstream")
        pin = core.git(source, "rev-parse", "HEAD").decode().strip()
        self.lock["commit"] = pin
        self.save()
        override = patch.object(core, "PIN", pin)
        override.start()
        self.addCleanup(override.stop)
        core.check(self.root, source)
        return source

    def test_upstream_worktree_only(self):
        source = self.pinned_fixture()
        original = (self.root / self.name).read_bytes()
        (source / self.name).write_bytes(original + b"# worktree only\n")
        core.check(self.root)
        self.assertEqual(core.git(source, "cat-file", "blob", f"{core.PIN}:{self.name}"),
                         original)
        with self.assertRaisesRegex(ValueError, "upstream mismatch: tools/validate.py"):
            core.check(self.root, source)

    def test_git_blob_replacement(self):
        source = self.pinned_fixture()
        spec = f"{core.PIN}:{self.name}"
        oid = core.git(source, "rev-parse", spec).decode().strip()
        changed = (source / self.name).read_bytes() + b"# replacement\n"
        (source / self.name).write_bytes(changed)
        (self.root / self.name).write_bytes(changed)
        self.lock["files"][self.name] = hashlib.sha256(changed).hexdigest()
        self.save()
        core.check(self.root)
        replacement = core.git(source, "hash-object", "-w", self.name).decode().strip()
        core.git(source, "replace", oid, replacement)
        # Independent positive control: ordinary Git sees the substituted bytes.
        visible = subprocess.check_output(["git", "-C", str(source), "cat-file", "blob", spec])
        self.assertEqual(visible, changed)
        with self.assertRaisesRegex(ValueError, "upstream mismatch: tools/validate.py"):
            core.check(self.root, source)
