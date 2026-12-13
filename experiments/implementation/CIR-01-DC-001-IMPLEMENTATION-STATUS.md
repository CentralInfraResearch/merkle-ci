# CIR-01-DC-001 implementation status

**Protocol:** CIR-01-EXP-001 v1.2.0, accepted at merge `1b848a77b0d19265e0bc80fad84e755895f6d878`.
**Study:** CIR-05-CASE-004, prospective registration.
**Claim:** CIR-01-C001 remains `proposed`.
**Measurement:** HOLD. No Click candidate tests, outcomes, commit-pair selection, or confirmatory measurements have been accessed or performed by this implementation work.

## Current prototype boundary

`tools/dc_001.py` is a deterministic, fail-closed decision-packet prototype. It accepts synthetic JSON snapshots and can:

- emit per-test `REUSE`, `RERUN`, or `UNVERIFIABLE` predictions from parent evidence and child pre-execution inputs;
- seal the prediction packet before accepting a separate child-validation packet;
- preserve the prediction while classifying post-decision validity and empirical agreement;
- keep whole-wheel provenance separate from per-test mapped member content;
- calculate an explicit decision-cost ledger and report validation cost separately;
- resolve a conservative subset of Python imports from synthetic source trees.

This is not yet a complete DC-001 collector or an eligible study implementation. In particular:

1. The caller currently supplies suite/test manifests; the prototype does not independently run or verify pytest collection against the pinned profile.
2. The caller supplies wheel-member and installed-byte records; the prototype checks internal bindings but does not inspect a wheel archive or installed environment itself. The manifest's completeness assertion is therefore not independently proven.
3. Parent trace input is model data. There is no process-tree tracer, raw trace artifact collector, tracer conformance harness, or provenance signature in this prototype.
4. Static closure handles a conservative Python subset and is not a general-purpose dependency resolver. It does not establish that collection or fixture setup is side-effect-free.
5. Evidence input digest binding, complete artifact inventory, dependency artifact acquisition/verification, and actual cost instrumentation remain to be integrated and reviewed.

These limits must produce `UNVERIFIABLE` or block study readiness. A synthetic pass cannot establish completeness for Click or any external project.

## Synthetic work performed

The current local suite includes synthetic controls for selective reuse, relevant source and lock changes, package-member mappings, unsupported inputs, missing trace coverage, packet tampering, prior failed-test evidence, decision/validation separation, and cost accounting. The latest full local run reported 36/36 tests passing. This is prototype evidence only; it is not GitHub CI evidence and does not satisfy all accepted protocol controls.

Two failed synthetic attempts were retained in the session work history: they exposed error-handling and child-data separation defects before the current passing run. Exact per-attempt artifacts still need to be attached before this history can count as reproducible research evidence.

## Readiness gates before any candidate access

- Bind every parent evidence and trace record to raw, content-addressed artifacts and verify them before prediction.
- Replace caller assertions for suite collection and wheel inventory with independent, pinned-profile collectors and exact byte verification.
- Implement and validate process-tree tracing, test attribution, shared-input attribution, and tracer controls.
- Demonstrate all DC-001 v1.1 synthetic controls, including child traces revealing omitted file, subprocess, clock, entropy, and network inputs.
- Reconcile closure inputs with the actual runner, collection behavior, locks, build process, and installed artifacts.
- Instrument all preregistered cost categories and verify aggregate denominators.
- Freeze implementation, commands, tool versions, controls, and outputs; obtain independent technical review and owner acceptance before any Click candidate execution.

