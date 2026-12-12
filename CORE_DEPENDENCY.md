# Pinned research-core dependency

[CASE-002 scope and intake](https://github.com/CentralInfraResearch/research-core/issues/3).
This is an engineering check only. No scientific evidence or decision is implied.

## Contract

[research-core.lock.json](research-core.lock.json) is UTF-8 JSON with exactly
four keys. Integer version 1 identifies the lock format. The repository is
`CentralInfraResearch/research-core`. The commit is
`2eaedc0a679dbf62988c8770b7fd07c91c34fa6f`.
The files object maps exactly tools/validate.py and
schemas/{claims,evidence,reviews}.schema.json to lowercase 64-hex SHA-256
of raw bytes. Keys are unique at every level. Only these literal relative
paths are accepted. Symlinks for these files, their directories or the lock
are rejected. Schema version remains 0.1.0.

The lock records the dependency. The checker and workflow separately fix the
allowed source, so changing only the lock cannot select another repository
or revision. Update all three, copy all four upstream files unchanged and
rerun both suites in a reviewed PR for a future upgrade. No live ref lookup.
The accepted Core introduces empty-claim rejection relative to the bootstrap
validator. There is no topic-specific modification to Core.

## Reproduce

From the topic root, with Python 3.10+ and standard library only, offline:

```sh
python3 -IB tools/check_core.py
python3 -IB tools/validate.py
```

Validation remains a separate command. Local hashes alone cannot establish
origin. For the full checks also use Git, Linux with symlink support and a
separate trusted checkout of the public upstream. One-time online setup
if that checkout is absent (choose a fresh sibling path):

```sh
git clone --no-checkout https://github.com/CentralInfraResearch/research-core.git ../core
git -C ../core checkout --detach 2eaedc0a679dbf62988c8770b7fd07c91c34fa6f
```

Run the following offline. CI checks the exact PR head, not a merge preview.
The Core runner fails on empty or entirely skipped suites.

```sh
set -e
python3 -IB tools/check_core.py --source ../core
python3 -IB -c 'from pathlib import Path; import sys; sys.path.insert(0, "../core/tools"); from run_tests import run; sys.exit(run(Path("tests").resolve()))'
(cd ../core && python3 -IB tools/run_tests.py && python3 -IB tools/mutations.py)
```

The checker verifies Git HEAD and compares each worktree file on both sides
with the corresponding committed blob. It does not authenticate a local
remote URL or audit the entire source tree. Use a clean, trusted Core clone
before executing its tests. CI gets that checkout from the fixed repository.
This assumes a reviewed workflow and checker. PR code can change either.

## Requirement map

| AC | Verification |
| --- | --- |
| 01 | test_header, test_duplicate_keys, test_file_set, test_malformed_digest, test_symlinks |
| 02 | test_local, test_empty_claims, existing topic validation, actual upstream byte check |
| 03 | test_source_controls exercises missing, uncommitted, wrong-HEAD and dirty sources, matching local edits and committed blob checks. CI also verifies the real pin. |
| 04 | Existing tests/test_gate.py, topic CLI, pinned Core run_tests.py and mutations.py |
| 05 | tests/test_dependency.py including test_missing_files_and_tampering and test_cli_fails_closed. The synthetic Git fixture substitutes a test-only pin. |
| 06 | Each draft PR links the baseline and reports the four digests. Actions records final revision and execution results. |
| 07 | Review the diff against the registered base. Acceptance remains with SGZ. |
