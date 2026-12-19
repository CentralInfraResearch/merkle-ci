# CIR-01 P2.2 — verifiable synthetic decision-input construction

**State:** implementation/conformance draft; synthetic Python projects only.
**Protocol:** CIR-01-EXP-001 v1.2.0 and CIR-01-DC-001 v1.1.0, unchanged.
**Predictor:** `tools/dc_001.py::predict`; unchanged by this work.
**Issue:** [merkle-ci #4](https://github.com/CentralInfraResearch/merkle-ci/issues/4), remains open.

## Scope and implementation

`tools/build_inputs.py` produces a normal DC-001 decision-input document from
a clean committed synthetic Python project. It calls the existing isolated
`collect_profile.collect` capture, requires its exact source commit and
consistent sorted pytest node IDs, resolves each collected test file with the
existing `dc_001.static_closure`, builds a deterministic restricted pure-Python
wheel, validates the wheel tag, ZIP inventory, `RECORD` hashes and sizes, and
materializes the wheel payload in a temporary directory to compare every
member byte-for-byte. It maps package members directly to source paths and
binds each source/config/lock byte to a blob in the exact Git revision.

The generated snapshot carries the existing suite, profile, `uv.lock`, build
lock, dependency-artifact and wheel-manifest digests expected by the existing
predictor. Runtime dependencies are accepted only when project declarations,
`uv.lock`, the separate artifact lock, wheel metadata and actual artifact bytes
agree. Missing, floating, duplicate, unexpected, untracked, symlinked,
malformed or contradictory inputs fail with `UNVERIFIABLE` and a nonzero CLI
status. Unsupported static closure remains represented as unsupported, which
the unchanged predictor treats conservatively.

The current static resolver incorrectly classified the target token in a
relative import such as `from .value import value` as an unresolved external
top-level dependency before resolving it locally. The correction skips that
external-name check for relative imports; the existing relative resolution
still rejects missing or escaping local targets. The integration control
checks a regular relative import and verifies the AST of `predict()` equals the
accepted main implementation. Collection-run namespace inode identifiers
remain in per-run provenance but are excluded from the decision profile hash;
the isolation mode, visible interfaces, routes, and isolated flag remain bound.
This avoids treating distinct ephemeral namespaces as a changed test profile.

For every resolved local import, the static closure now also includes each
existing `__init__.py` between the resolved module and its selected source
root, because Python executes those regular-package initializers during import.
Unsafe or unreadable initializer paths fail closed. A synthetic two-revision
control changes only a package initializer: the dependent test's observed
result changes and its prediction becomes `RERUN`, while an unrelated test is
`REUSE` and the shared suite/profile/lock inputs remain unchanged. This is a
per-test invalidation, not a global one.

## Synthetic build and evidence limits

The wheel builder is intentionally narrow: it constructs a deterministic
`py3-none-any` wheel from explicitly listed local packages and uses only the
Python standard library. The project build lock pins the exact builder source
digest and has no external build requirements. This is not a general PEP 517
frontend and does not establish a reproducible third-party build. The output's
existing `installed_sha256` schema field denotes the exact extracted wheel
payload in a disposable materialization directory; no pip installer or project
build hook executes. Dependency wheels are verified as locked binary inputs,
but this synthetic control does not install or execute their code.

The collection trace remains `UNVERIFIED`, and every generated provenance
record says `prediction_eligible: false`. The collector records the network
namespace inode, visible interfaces and IPv4/IPv6 route tables from inside the
pytest process. Hosted CI builds a dedicated runtime image, then executes the
collector in a Docker container with `--network none`, a read-only root and
project mount, dropped capabilities, and only the capture directory writable.
The collector fails closed unless its namespace differs from the host and
exposes no non-loopback interfaces or non-loopback routes. The isolated
container may retain local loopback routes. The per-run namespace inode remains
in provenance, but is deliberately not a decision-profile field because it is
ephemeral across otherwise identical isolated captures. This avoids both runner
restrictions encountered with bubblewrap's loopback setup and the denied
`unshare` UID-map operation, without granting the project network access. The
decision integration test adds a
separate, explicit closed-world synthetic parent receipt as test-oracle data.
That receipt is not runtime trace evidence. In this host environment the
kernel disables unprivileged user namespaces, so the local integration test
uses a test-only adapter that invokes actual pytest collection on disposable
synthetic fixtures while retaining `trace_completeness: UNVERIFIED`. Hosted CI
sets `CIR01_REQUIRE_COLLECTION_CAPTURE=1` and must exercise the real
Docker `--network none` collector; the adapter cannot satisfy that gate.

No external project, test source, result, CI run, commit-pair measurement,
Click data or candidate outcome was accessed or executed. No performance,
utility, completeness, study-readiness or scientific-claim conclusion follows
from these controls. The original protocol, sealed prediction and claim status
are unchanged.

## Reproduction

On the pinned hosted runtime image, with pytest 8.4.2 and `strace`:

```sh
docker build --file tests/collection-runtime.Dockerfile --tag cir01-collection-runtime:ci .
export CIR01_NETWORK_ISOLATION=docker-network-none
export CIR01_COLLECTION_IMAGE=cir01-collection-runtime:ci
export CIR01_REQUIRE_COLLECTION_CAPTURE=1
PYTEST_DISABLE_PLUGIN_AUTOLOAD=1 PYTHONDONTWRITEBYTECODE=1 \
  python -m unittest -v tests.test_collector tests.test_build_inputs
python3 -IB tools/check_core.py
python3 -IB tools/validate.py
```

To construct an input for a disposable project, the project must be a clean Git
checkout with `pyproject.toml`, `uv.lock`, `build.lock.json`,
`dependency-artifacts.lock.json`, and locked dependency wheel files under
`dependency-artifacts/`. `build.lock.json` must name
`cir01-synthetic-wheel-builder/v1`, have an empty `requirements` list, and bind
the SHA-256 of `tools/build_inputs.py`. Run:

```sh
python3 tools/build_inputs.py /path/to/clean-synthetic-project /tmp/cir01-input
```

The output contains `decision-input.json`, `input-provenance.json`, the raw
collection capture, and the deterministic project wheel. A failed gate exits
2 and does not emit a decision input.

## Requirement-to-control map

| Requirement | Control | Expected result |
|---|---|---|
| Actual collected test inventory, sorted and unique | `test_real_collection_wheel_verification_and_unchanged_predictor_integration`; `test_collector_duplicate_or_inconsistent_inventory_fails_closed` | Exact pytest node IDs become the DC-001 `tests` keys; inconsistent inventory emits no input |
| Isolated capture remains network-disabled and output-writable | collector positive control and hosted strict test | Docker `--network none`; network namespace differs from host, only loopback is visible, routes (if any) use loopback only; project is read-only and only `/tmp/out` is writable |
| Byte-complete wheel tags and source binding | `test_wheel_record_detects_byte_mutation_and_duplicate_members`; end-to-end project wheel control | Duplicate members, bad RECORD/digests or source mismatch fail; each emitted source mapping is checked against the exact Git blob |
| Dependency, profile and lock binding | `test_missing_dependency_artifact_and_uv_lock_conflict_fail_closed`; end-to-end profile digests | Actual artifact bytes, artifact lock, `uv.lock`, profile and build-lock digests are bound; disagreement fails closed |
| Static closure integration with unchanged DC-001 predictor | end-to-end integration control | Unchanged relevant inputs yield synthetic REUSE; irrelevant package wheel change preserves REUSE; relevant imported source change yields RERUN; `predict()` AST SHA-256 matches accepted main `e6c0fb38b5bedb6d9a0eed9543058077a8360090` |
| Collection and unsupported input fail closed | `test_missing_or_unverifiable_collection_never_emits_decision_input`; unsupported closure path in predictor controls | No eligible input on incomplete capture; unsupported closure cannot yield favorable reuse |

## Open validations

- Hosted exact-HEAD CI must pass using the Docker network-none collector. The
  local test sandbox cannot start a Docker network-none container or create
  the required namespace. The first hosted
  attempt failed because bubblewrap could not configure loopback
  (`RTM_NEWADDR: Operation not permitted`); the second showed that the runner
  also denies creation of the user namespace (`uid_map: Operation not
  permitted`). Both attempts were failed validation runs, not passing results.
- Research Core stdio MCP is not present in the active tool/configuration set;
  the exact-main-revision pinned query remains `UNVERIFIED` until that service
  is available.
- The general PEP 517 build and dependency-resolution path is outside this
  synthetic-only implementation and remains open under issue #4.
- Complete test-level runtime trace provenance, reproducible external builds,
  candidate-project execution, measured costs and scientific validation remain
  unestablished.
