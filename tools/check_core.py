"""Check vendored bytes offline, optionally against a trusted Core checkout."""
import argparse
import hashlib
import json
from pathlib import Path
import re
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]
REPO = "CentralInfraResearch/research-core"
PIN = "2eaedc0a679dbf62988c8770b7fd07c91c34fa6f"
FILES = ("tools/validate.py", "schemas/claims.schema.json",
         "schemas/evidence.schema.json", "schemas/reviews.schema.json")
LOCK = "research-core.lock.json"


def unique(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError(f"duplicate key: {key}")
        result[key] = value
    return result


def read(root, name):
    path = root / name
    if path.is_symlink() or path.parent.is_symlink() or not path.is_file():
        raise ValueError(f"missing or unsafe file: {name}")
    return path.read_bytes()


def parse_lock(root):
    lock = json.loads(read(root, LOCK).decode("utf-8"), object_pairs_hook=unique)
    if type(lock) is not dict or set(lock) != {"version", "repository", "commit", "files"}:
        raise ValueError("invalid lock fields")
    if type(lock["version"]) is not int or lock["version"] != 1:
        raise ValueError("unsupported lock version")
    if lock["repository"] != REPO or lock["commit"] != PIN:
        raise ValueError("unexpected source or commit")
    files = lock["files"]
    if type(files) is not dict or set(files) != set(FILES):
        raise ValueError("invalid file set")
    for value in files.values():
        if not isinstance(value, str) or not re.fullmatch("[0-9a-f]{64}", value):
            raise ValueError("invalid SHA-256")
    return files


def git(source, *args):
    return subprocess.check_output(
        ["git", "--no-replace-objects", "-C", str(source), *args],
        stderr=subprocess.PIPE)


def check(root, source=None):
    files = parse_lock(root)
    if source is not None:
        source = source.resolve(strict=True)
        if (source == root.resolve() or not (source / ".git").exists()
                or git(source, "rev-parse", "--show-prefix").strip()
                or git(source, "rev-parse", "--verify", "HEAD").strip() != PIN.encode()):
            raise ValueError("wrong source checkout or HEAD")
    for name in FILES:
        local = read(root, name)
        if hashlib.sha256(local).hexdigest() != files[name]:
            raise ValueError(f"local digest mismatch: {name}")
        if source is not None:
            blob = git(source, "cat-file", "blob", f"{PIN}:{name}")
            if read(source, name) != blob or local != blob:
                raise ValueError(f"upstream mismatch: {name}")
    return files


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source", type=Path, help="trusted research-core checkout")
    args = parser.parse_args()
    try:
        files = check(ROOT, args.source)
    except (ValueError, OSError, subprocess.CalledProcessError) as error:
        sys.exit(f"FAIL: {error}")
    print("PASS", "upstream + local" if args.source else "local only", REPO, PIN)
    for name in FILES:
        print(files[name], name)


if __name__ == "__main__":
    main()
