# CIR-01-TRACER-ELIGIBILITY-001 — Positive observation and prediction boundary

**Status:** synthetic evidence note; not a Click measurement  
**Claim:** CIR-01-C001 remains proposed  
**Measurement:** HOLD

## Reproducible CI evidence

At topic revision de9ffab6cb416c2caa69c3adfac24cb4278aaccc, GitHub Actions run 49161265252 checked out the exact proposed revision and passed the integrated Research CI workflow. Its log records:

- Core regression suite: 35 tests passed.
- Dedicated runtime tracer suite: 7 tests passed, including the actual OS-trace control and pytest whole-protocol wrapper.
- Topic regression suite: 47 tests passed.
- Core mutation suite: 18/18 targeted mutations killed.
- Deterministic research snapshot generation, artifact upload, same-run download, and read-back verification: all passed.

The seven tracer tests are repeated executions of tests also in the topic suite, not seven additional unique tests. The snapshot artifact is run-bound: [artifact 16696047092](https://github.com/CentralInfraResearch/merkle-ci/actions/runs/49161265252/artifacts/16696047092).

The documentation-only revision `58d7a58824528b695141b2d7b6476519cd4040b9` had a same-run artifact read-back failure in both the original attempt and failed-job retry of run [49163239374](https://github.com/CentralInfraResearch/merkle-ci/actions/runs/49163239374). Upload succeeded with IDs `16696539344` and `16696219984`, while the downloader failed to resolve the requested ID (the retry listed one artifact but still reported the supplied ID missing). That revision's overall CI was not PASS; this failure is retained as an observed workflow event.

The follow-up evidence revision `eab179a5c32758c832d5b6397ae843f58e52bf84` passed the clean integrated workflow [49163602885](https://github.com/CentralInfraResearch/merkle-ci/actions/runs/49163602885): core 35/35, tracer 7/7, topic 47/47, 18/18 mutations, snapshot upload and same-run read-back all succeeded. The verified snapshot identifies the exact topic revision and digest. Its artifact is [16697105872](https://github.com/CentralInfraResearch/merkle-ci/actions/runs/49163602885/artifacts/16697105872). Thus the earlier failure is attempt/run-specific evidence, not a persistent failure in the current workflow; it is not erased from the record.

## What the positive control establishes

The required test executes a marked synthetic pytest project with file reads, mmap, a child process, and clock calls under strace. CI requires the real capture to return CAPTURED_SYNTHETIC and checks positive open/read/mmap/execve counts. A missing strace or UNVERIFIABLE capture fails the required CI step.

This demonstrates that the selected OS events can be captured in this pinned CI environment and that the pytest protocol wrapper runs with fixture setup/teardown in scope. It does not show that every dependency was observed or attributed.

## Existing positive decision control and evidence boundary

The synthetic decision engine test named test_selective_reuse_and_whole_wheel_digest_is_provenance exercises a REUSE result on caller-supplied parent/child manifests. It is a positive control for the decision function, not for the authenticity or completeness of the manifest evidence.

At the pinned implementation, validate_decision_input accepts parent evidence and trace records as JSON fields with complete/coverage declarations and content digests. The decision engine checks those internal bindings; this path does not independently collect the trace or prove that the declared trace is complete. The runtime tracer report, even after a successful selected-event capture, always retains trace_completeness=UNVERIFIABLE and prediction_eligible=false.

The new end-to-end bridge control [test_trace_prediction_bridge.py](../../tests/test_trace_prediction_bridge.py) connects a real synthetic strace capture to the predecision DC-001 input: it binds the capture report digest into the trace record, preserves the trace coverage as `selected_events_only`, and requires every prediction to remain `UNVERIFIABLE`. The control passed in [run 49166168016](https://github.com/CentralInfraResearch/merkle-ci/actions/runs/49166168016): 35/35 Core tests, 7/7 dedicated tracer tests, 48/48 topic tests, 18/18 Core mutations, plus snapshot artifact upload and same-run read-back ([artifact 16698241071](https://github.com/CentralInfraResearch/merkle-ci/actions/runs/49166168016/artifacts/16698241071)). The bridge shows that a digest-bound observed trace reaches the decision input and is refused for insufficient coverage. It does not show complete dependency collection or positive prediction eligibility.

Therefore the evidence separates three results:

| Property | Evidence result | Current boundary |
|---|---|---|
| Positive selected OS observation | Demonstrated by the required synthetic CI capture | Selected operations only |
| Synthetic REUSE branch | Demonstrated by deterministic decision tests | Caller-supplied synthetic evidence |
| Verified runtime dependency completeness sufficient for positive prediction | Not demonstrated | No integrated, independently verified complete trace exists |

No current result supports a Click prediction, candidate access, commit-pair selection, or confirmatory measurement. A future positive eligibility gate must verify raw evidence provenance, complete dependency inventory, child/test attribution, and closure before enabling prediction. Until then, measured inputs without independently verified completeness remain UNVERIFIABLE.

## Sources

- [Pinned implementation status and limitations](../implementation/CIR-01-DC-001-IMPLEMENTATION-STATUS.md).
- [Runtime tracer test](../../tests/test_runtime_trace.py).
- [Decision-engine tests](../../tests/test_dc_001.py).
- [Trace-to-prediction bridge test](../../tests/test_trace_prediction_bridge.py).
- [Bridge CI run 49166168016](https://github.com/CentralInfraResearch/merkle-ci/actions/runs/49166168016).
- [Integrated workflow run 49161265252](https://github.com/CentralInfraResearch/merkle-ci/actions/runs/49161265252).
- [Follow-up workflow run 49163602885](https://github.com/CentralInfraResearch/merkle-ci/actions/runs/49163602885).

## Bounded positive and negative DC-001 control

At topic HEAD `7b475a6890a01a14871d5a37bc32d9f44117c886`, Research integrity CI [run 49170546673](https://github.com/CentralInfraResearch/merkle-ci/actions/runs/49170546673) passed. The integrated job ran 49 topic tests; the new `test_verified_static_closure_reuses_then_changed_dependency_reruns` passed. Core regressions and targeted mutations, the real selected-event tracer and bridge controls, and Research CI snapshot upload/read-back also passed in the same run.

The synthetic control independently re-reads each source file named by `static_closure` and verifies raw-byte SHA-256 and mode before constructing DC-001 inputs. Under its explicitly declared closed-world fixture oracle, an unchanged child closure produced `REUSE`. After changing the imported `demo.py` bytes, the pre-execution decision was `RERUN` with reason `fingerprint changed`; only then was the child test executed, and it failed as expected. The test runs Python with bytecode caching disabled so the changed same-size source is not masked by a stale `.pyc` file.

This demonstrates the positive and negative decision branches for a tiny synthetic fixture whose no-dynamic-input property is stipulated by the test. It does **not** make the actual OS tracer complete, authenticate the synthetic closed-world receipt, or establish eligibility for Click or another external project. The integrated real-trace bridge continues to return `UNVERIFIABLE` for selected-event coverage.

### Preserved failed attempts

- [49168954054](https://github.com/CentralInfraResearch/merkle-ci/actions/runs/49168954054): first attempt did not produce the expected `REUSE`; exact cause was not established.
- [49169187024](https://github.com/CentralInfraResearch/merkle-ci/actions/runs/49169187024): generated fixture had a syntax error.
- [49169385473](https://github.com/CentralInfraResearch/merkle-ci/actions/runs/49169385473) and [49169516022](https://github.com/CentralInfraResearch/merkle-ci/actions/runs/49169516022): changed-dependency child unexpectedly passed; the second run showed that the intended fixture behavior was not established.
- [49169971112](https://github.com/CentralInfraResearch/merkle-ci/actions/runs/49169971112): an attempted `__file__` provenance assertion was correctly rejected by static closure as an unbound file input.
- [49170176096](https://github.com/CentralInfraResearch/merkle-ci/actions/runs/49170176096): the source-path assertion established the fixture module path, but the child still passed because the interpreter reused bytecode after a same-size, rapid source rewrite. The next control disabled bytecode caching and passed at [49170546673](https://github.com/CentralInfraResearch/merkle-ci/actions/runs/49170546673).

The failures are retained as development evidence and are not counted as successful measurements.
