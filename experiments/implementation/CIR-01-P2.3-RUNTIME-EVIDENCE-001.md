# CIR-01 P2.3 — Runtime evidence and measured costs

**Status:** synthetic implementation and controls; draft review.  
**Input baseline:** `merkle-ci` main `0ed372362895bf7797d1210399c58bc114ff782a`.  
**Normative inputs:** CIR-01-EXP-001 v1.2.0 and CIR-01-DC-001 v1.1.0, unchanged.  
**Scope:** disposable local Python projects only. No external project or outcome was accessed or run.

## Result in brief

The P2.3 path now binds actual pytest outcome records, selected Python audit events, OS trace bytes, test static-input byte digests, source revisions, and the decision-input digest into content-addressed records. Parent observations are passed to the unchanged DC-001 predictor before any child test execution. Because the observed trace cannot establish complete dependency coverage, the actual-evidence prediction is `UNVERIFIABLE`; no synthetic completeness assertion upgrades it.

The child full-suite baseline and the separate post-decision traced validation each run three times after the prediction packet has been sealed. The packet remains byte-identical. Stable observed outcomes are recorded separately; because the prediction is not `REUSE`, those outcomes are not treated as validation of a reuse decision. The synthetic cost ledger records no avoided test time and makes no utility claim.

## Evidence binding and attribution

`tools/runtime_evidence.py` checks the trace report's self-digest and the raw SHA-256 values for `process-tree.strace`, `python-audit.json`, stdout, and stderr. It recomputes the decision-input digest from the supplied snapshot, requires that snapshot's revision to match the run, and requires the supplied static closures to equal the closures in that snapshot. It rejects a changed raw audit file, a changed input-snapshot closure, and a static source/configuration file whose bytes no longer match the collected digest. The resulting binding includes the exact source revision and decision-input digest, per-test terminal result hashes, static closures, test-attributed audit event indices, shared pre-test event indices, and events that cannot be attributed to a collected test.

The two-test attribution control uses a shared pytest fixture that reads the same tracked `pytest.ini` for each test. The binder records those observed path events under the corresponding test IDs and keeps collection-time events in the shared set. The observation records a path, not consumed bytes. The predictor's closure input must still independently contain the exact file bytes; runtime observation does not add a dependency retroactively.

The main P2.3 fixture derives parent test outcomes from the three actual raw captures. Its parent trace record contains the raw artifact digests and each binding digest. The trace coverage field remains `unverifiable`. The unchanged predictor therefore emits `UNVERIFIABLE` for the tested edge. This is the intended fail-closed result, not a failed experiment or a claim that the tracer is complete.

## Cost measurement

`tools/cost_measure.py` measures the twelve existing DC-001 preregistered decision-cost categories: setup, checkout, verification, collection, static resolution, lock resolution, child build, wheel mapping, parent trace capture, trace processing, closure, and serialization. Missing categories remain explicitly unmeasured; the integrated ledger refuses to form unless all twelve are present. Shared synthetic fixture setup is timed separately and allocated to the single synthetic edge.

The harness records three post-seal untraced child full-suite wall times and per-test durations from JUnit XML, preserving each run's XML and stdout/stderr. These furnish a synthetic `C_full` baseline only. A separate `C_validation` wall measurement covers the copied child fixture, three post-decision trace runs, raw-evidence binding, and the validator call; it is excluded from decision cost. The decision-cost report also retains CPU observations, process RSS high-water observations, and recorder-process physical read-byte deltas where available. RSS is a process-lifetime high-water value, not phase-isolated peak memory. `/proc/self/io` excludes subprocess descendants. These scopes are recorded with the measurements.

The cost categories do not alter the accepted protocol or DC-001 predictor. The observed synthetic edge has an `UNVERIFIABLE` prediction and zero predicted reuse tests; consequently its gross avoided runtime is zero for this ledger and the result cannot establish utility or savings. This one synthetic edge is not the preregistered external sample.

## Controls

| Requirement | Control and observed behavior |
| --- | --- |
| Actual outcomes and traces bind to raw evidence | Three actual parent captures; report and raw-file digests are linked to test results and exact input/source digests. |
| Per-test versus shared attribution | Two-test fixture reads a shared tracked configuration from both test intervals; test events and pre-test shared events remain separate. |
| Trace observation is not completeness | Every capture and binding remains `UNVERIFIABLE`; the actual-evidence predictor packet is also `UNVERIFIABLE`. |
| Positive and negative trace controls | Existing `test_runtime_trace.py` positive syscall/file observations and blind-spot controls run in the full topic suite; P2.3 additionally requires actual successful synthetic captures. |
| Raw evidence mutation | Appending a byte to the captured audit report is rejected against its recorded digest. |
| Input snapshot/closure mismatch | A modified snapshot closure is rejected when it no longer equals the closure supplied for raw-input verification. |
| Source input mutation after capture | Changing a static input byte is rejected against the source-closure digest. |
| Decision/validation separation | Prediction is sealed before all child executions; exact packet bytes are checked after full-suite and traced child runs. |
| Missing costs | Unmeasured categories are listed, not filled with zero; a complete cost ledger requires every preregistered category. |
| Relevant and irrelevant dependency behavior | Existing synthetic controls retain per-test `RERUN` for relevant changes and `REUSE` for unchanged closures under their explicit synthetic oracle; an irrelevant wheel-only member change does not cause global invalidation. The P2.3 raw-trace path itself remains fail-closed. |

## Limits

- `strace` and selected Python audit events are partial observations. They do not prove all reads, imports, memory-mapped use, clock/entropy behavior, or child-process attribution.
- Audit events are notifications; a user process can emit a spoofed audit event. Existing controls demonstrate this limitation.
- A path event does not authenticate the bytes actually consumed. Exact source/configuration bytes are separately checked against static-input digests.
- The attribution fixture intentionally performs a runtime file read; static analysis marks unsupported dynamic file access. Its role is to test event attribution, not to make that decision eligible.
- Synthetic closed-world conformance helpers in earlier P2.2 tests remain algorithm controls only. They are not substituted for P2.3 raw runtime evidence.
- The synthetic package builder is not a general PEP 517 build frontend. No result here establishes real-project completeness, utility, generality, or Click readiness.
- Cost values are host/profile-specific synthetic observations. They are not externally comparable performance results.

## Reproduction

Build the pinned network-isolated collection image, then run the P2.3 controls:

```sh
docker build --file tests/collection-runtime.Dockerfile --tag cir01-collection-runtime:ci .
env CIR01_TEST_PYTEST=/path/to/pinned/pytest \
  CIR01_REQUIRE_COLLECTION_CAPTURE=1 \
  CIR01_REQUIRE_POSITIVE_TRACE=1 \
  CIR01_NETWORK_ISOLATION=docker-network-none \
  CIR01_COLLECTION_IMAGE=cir01-collection-runtime:ci \
  PYTEST_DISABLE_PLUGIN_AUTOLOAD=1 PYTHONDONTWRITEBYTECODE=1 \
  python -m unittest -v \
  tests.test_build_inputs.CollectedInputBuilderTests.test_p23_synthetic_runtime_evidence_and_measured_cost_pipeline \
  tests.test_build_inputs.CollectedInputBuilderTests.test_p23_runtime_binds_per_test_and_shared_events_without_completeness_claim
```

The research-integrity workflow runs the full topic suite and uploads the generated synthetic evidence bundle as a run artifact. The bundle includes a SHA-256 inventory of the executable, tests, protocol files, and workflow, a source tar tied to the exact implementation commit, and the runner/tool profile. That artifact is tied to the exact workflow revision and run; it is not a long-term archive or a scientific publication.

## Local implementation-run record

On 2026-12-19, the complete local topic suite passed **72/72** using Python 3.14.4 and pytest 8.4.2, with the network-none collection image `sha256:c0b96e255e51498471c8158f9cd3bf909c4a16150021cbf6eb2d5216e12a7e10`. `tools/check_core.py`, `tools/validate.py`, bytecode compilation, and `git diff --check` also passed. Hosted CI at the final signed PR HEAD remains the authoritative branch check.

Two failed development attempts are retained as implementation history, not research outcomes. An early assertion expected a `REUSE` from an observed but incomplete trace; it failed and was corrected to require `UNVERIFIABLE`. One full-suite attempt also timed out while the attribution-only fixture redundantly invoked the Docker collection probe; the attribution control was narrowed to the existing static resolver plus the actual runtime capture, while the main P2.3 integration continues to exercise the network-isolated input builder. The subsequent full suite passed.

## Protocol and claim status

No protocol, algorithm, frozen candidate population, historical evidence, or claim record is changed. No Click code, tests, CI outcomes, or external-project data were inspected or executed. No scientific claim is promoted. The merkle-ci #4 issue remains open for its existing acceptance criteria and later approved external study.

## Independent review corrections — PR #22

The first review of this implementation reproduced two integrity defects. The original implementation read the report and Python audit JSON separately from the bytes used for their provenance digests; a file replacement between reads could therefore make the parsed record differ from the digest-bound record. It also checked the child Git revision during post-decision binding but omitted comparison of the sealed `child_input_sha256` to the canonical digest of the supplied child snapshot.

Both defects have deterministic regression controls. `bind_capture()` now reads every raw capture artifact once into immutable `bytes`; report and audit parsing and provenance digests use those same byte objects. The race controls replace each JSON file immediately after its first read: the binding must retain the original digest and original parsed test/trace semantics. A separate control supplies a changed child input snapshot under the same child Git revision and requires rejection against the sealed prediction digest.

The evidence archive now preserves `parent-decision-input.json`, the exact evidence-enriched parent object passed to the unchanged predictor. The archive-generation control independently reloads that file and recomputes the packet's `parent_input_sha256`, the embedded parent evidence digest, the observed-trace digest, each binding digest, and the links from binding raw-artifact digests to the preserved capture bytes. This establishes offline re-checkability of the packet's parent input from the included evidence package; it does not establish trace completeness. Trace status remains `UNVERIFIABLE` and prediction eligibility remains false.

The three new targeted regressions first failed against the reviewed implementation and passed after the correction. The host system interpreter lacked pytest, so the complete local topic suite was rerun in an isolated Python 3.14.4 virtual environment with pytest 8.4.2 and the pinned network-none Docker collection image: **75/75 passed**. The resulting exact-revision synthetic evidence bundle has 83 indexed files with no digest mismatch; the parent and child decision-input digests, three parent binding digests, trace/evidence digests, and raw-capture links were independently recomputed. The hosted CI at the new signed exact HEAD remains the required final branch validation.
