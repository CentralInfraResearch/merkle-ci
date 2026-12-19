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

1. The decision engine still consumes caller-supplied suite/test manifests. A separate isolated pytest collection-capture prototype now exists, but it is not integrated into the decision packet or yet validated in the pinned CI runtime.
2. The caller supplies wheel-member and installed-byte records; the prototype checks internal bindings but does not inspect a wheel archive or installed environment itself. The manifest's completeness assertion is therefore not independently proven.
3. Parent trace input is model data. A new synthetic-only harness combines selected Python audit events and whole-pytest-protocol test markers with an external `strace -f` process-tree trace. Python events are test-scoped; OS events and descendant I/O are not proven test-attributed. The combined trace is not a complete dependency trace or provenance evidence.
4. Static closure handles a conservative Python subset and is not a general-purpose dependency resolver. It does not establish that collection or fixture setup is side-effect-free.
5. Evidence input digest binding, complete artifact inventory, dependency artifact acquisition/verification, and actual cost instrumentation remain to be integrated and reviewed.

These limits must produce `UNVERIFIABLE` or block study readiness. A synthetic pass cannot establish completeness for Click or any external project.

## Collection capture prototype (not study-ready)

`tools/collect_profile.py` now captures pytest's exact sorted node IDs from a
clean pinned checkout using `pytest --collect-only`, with plugin autoload
disabled, the source tree mounted read-only, a dedicated writable output
directory, no network namespace, and a raw `strace -f` syscall log. The report
hashes the collection trace and output streams and records the source commit,
profile-file hashes, tool paths, and elapsed time. Three synthetic tests cover
successful capture and fail-closed handling of a missing trace or nonzero
collection exit.

This only closes part of the collection/trace gap. `strace` capture during
collection is not a test-level runtime tracer: it does not bind file contents
at read time, prove clock/entropy completeness (including VDSO paths), attribute
subprocess inputs to individual tests, establish fixture side-effect freedom,
or provide a verified wheel-member map. The emitted report therefore always
sets `prediction_eligible: false` and `trace_completeness: UNVERIFIED`, even
when collection itself is captured successfully. This tool is not yet a full
implementation of the accepted tracing requirement and must not be used on
Click candidate revisions.

`tools/runtime_trace.py` adds a synthetic-only harness. It runs only a marked,
non-Git fixture, requires pytest and `strace`, rejects xdist, brackets the full
pytest runtest protocol (including fixture setup/teardown), and records selected
Python audit events with test IDs. It also captures an OS-level `strace -f`
process-tree log for file, read, mmap, process, clock, entropy, and socket
syscalls. Controls use actual safe file, subprocess, local socket, mmap,
pre-opened-FD, and clock operations; they also test positive synthetic syscall
records and missing-newline/size-limit truncation signals. Reports always retain
the known blind spots and set `trace_completeness: UNVERIFIABLE` and
`prediction_eligible: false`. The seven targeted tests passed in the available
venv. On this host, the `strace` subprocess returned an empty trace and a
nonzero exit, which the harness recorded as `UNVERIFIABLE`; therefore positive
OS-trace capture is not established by this run. The pytest protocol-wrapper
test is skipped when the current interpreter lacks pytest, as in the repository
CI's system Python. These results are not CI evidence or proof of the accepted
runtime-tracing gates.

In particular, strace process-tree following does not prove that every
descendant remains traceable or bind its I/O to an individual test. An `open`
event does not bind the exact consumed bytes; pre-opened file-descriptor reads
are difficult to attribute; `mmap` records the mapping request, not the bytes
later faulted in; and VDSO clock reads may bypass syscall tracing. The size and
terminator checks detect some trace truncation but cannot prove that no events
were lost. A successful observed operation therefore cannot establish trace
completeness.

The host-specific prerequisites (`bwrap`, `strace`, the pinned pytest runtime)
and the sandbox's ability to create namespaces have not yet been validated in
the repository CI environment. The helper is an implementation experiment;
its synthetic unit tests do not attest successful isolated execution.

## Review findings F01–F02: pinned positive tracer gate

The first revision of the positive-control gate was blocked before test execution because `ubuntu-latest` resolved to Ubuntu 26.04, where the pinned CPython 3.13.7 was unavailable. CI run [49160567075](https://github.com/CentralInfraResearch/merkle-ci/actions/runs/49160567075) records that environment failure. The workflow now pins Ubuntu 24.04 and CPython 3.13.7, with pytest 8.4.2 and its direct runtime dependencies pinned; the positive-control environment sets `CIR01_REQUIRE_POSITIVE_TRACE=1`, so an `UNVERIFIABLE` capture fails the test instead of silently passing. The workflow also requires `strace` to exist.

At HEAD `b7ea97e64dab98c0652f8d0b76b4178286f0e51e`, CI run [49160669971](https://github.com/CentralInfraResearch/merkle-ci/actions/runs/49160669971) passed. Its log shows the pinned Core regressions (35/35), the dedicated runtime-trace suite (7/7), including the real OS-trace positive control and pytest protocol-wrapper integration, and the topic suite (47/47). The real capture test's required positive assertions passed; reports still explicitly retain `trace_completeness=UNVERIFIABLE` and `prediction_eligible=false`. This verifies selected real operations and the pytest wrapper under the pinned CI runtime, not complete dependency observation or safe positive reuse. The earlier sandbox `UNVERIFIABLE` result remains a valid fail-closed observation from a different environment.

## Synthetic work performed

The current local suite includes synthetic controls for selective reuse, relevant source and lock changes, package-member mappings, unsupported inputs, missing trace coverage, packet tampering, prior failed-test evidence, decision/validation separation, and cost accounting. The latest full local run reported 36/36 tests passing. This is prototype evidence only; it is not GitHub CI evidence and does not satisfy all accepted protocol controls.

Two failed synthetic attempts were retained in the session work history: they exposed error-handling and child-data separation defects before the current passing run. Exact per-attempt artifacts still need to be attached before this history can count as reproducible research evidence.

## Readiness gates before any candidate access

- Bind every parent evidence and trace record to raw, content-addressed artifacts and verify them before prediction.
- Integrate the independent collection capture with the pinned profile and replace caller assertions for wheel inventory with exact byte verification.
- Implement and validate test-runtime process-tree tracing, shared-input attribution, and tracer controls. The current Python audit observer is synthetic-only and does not close this gate.
- Demonstrate all DC-001 v1.1 synthetic controls, including child traces revealing omitted file, subprocess, clock, entropy, and network inputs.
- Reconcile closure inputs with the actual runner, collection behavior, locks, build process, and installed artifacts.
- Instrument all preregistered cost categories and verify aggregate denominators.
- Freeze implementation, commands, tool versions, controls, and outputs; obtain independent technical review and owner acceptance before any Click candidate execution.

## Review finding closure at current draft HEAD

The three findings from the initial technical review have targeted synthetic controls and corresponding implementation changes:

- **Runtime dependency fail-closed behavior:** the static resolver rejects runtime-sensitive imports, unresolved external imports, dynamic/reflection calls, unbound file reads, and filesystem-state probes including `exists`, `is_file`, `is_dir`, `stat`, and `resolve`. Unsupported cases cannot produce a justified REUSE prediction.
- **Unique edge identity:** cost aggregation rejects duplicate edge rows and requires the edge key to equal the sealed packet's exact parent/child revision pair.
- **Savings bound to sealed REUSE:** every cost row is digest-bound to its prediction packet; its reused-test cost keys must equal exactly the packet's REUSE test IDs. Missing, extra, or unbound costs are rejected.

The first new filesystem-probe control initially failed because `Path.exists()` was not recognized. That failure was retained in CI run `49132546643`; the resolver was corrected and the same control passed at HEAD `54624a6c04db6278c7e95abad149749eb75a7c8d`, CI run `49133350719`.

At that HEAD, GitHub Actions reported 37/37 local prototype regressions PASS. The pinned accepted Core ran its 24-test regression suite and 18 targeted mutations successfully. This confirms only these synthetic controls and does not complete the collector/tracer readiness gates listed above.

## P2 synthetic conformance follow-up

The focused P2 work adds a create-once decision-packet writer and targeted
controls for deterministic packet bytes/digest, attempted packet replacement,
shared profile/suite changes, a referenced but unmapped wheel member, and
post-decision traces exposing omitted file, subprocess, clock, entropy, or
network inputs. The accepted EXP-001 v1.2.0 and DC-001 v1.1.0 files remain
unchanged and their SHA-256 digests are recorded in
`CIR-01-DC-001-SYNTHETIC-CONFORMANCE-001.md`.

The focused synthetic run reported 24/24 PASS under Python 3.14.4 and pytest
8.4.2 with the pinned direct dependencies. One initial attempt did not execute
the synthetic integration fixture because pytest was absent; the rerun after
installing the pinned dependencies passed. Hosted CI under the repository's
pinned Python 3.13.7 runtime remains the exact-HEAD acceptance gate.

This follow-up does not close study readiness. The collector, independently
verified exhaustive wheel inventory, complete real-runtime trace provenance,
and measured cost instrumentation remain incomplete. No external-project
source, tests, outcomes, CI, or commit-pair data were inspected or executed;
no Click measurement or claim promotion occurred.

The later snapshot-artifact workflow is in a separate draft PR #7. It pins the P1 Research CI Core draft at `ec140b9991b9b4c57af997a490928a90a230356e`; that does not change the accepted dependency pin used by this prototype.

## EXP-001 v1.2.0 post-validation conformance correction

At the request for Merkle CI #20, `validate_prediction` was corrected so the
post-decision evidence-validity verdict (`VALID`/`INVALID`/`UNVERIFIABLE`) and
the stable empirical outcome comparison (`AGREEMENT`/`FALSE_REUSE`/
`UNVERIFIABLE`) are computed independently. Validation schema v2 accepts three
trace records and three terminal-result records per reused test. Parent result
runs are copied into the sealed decision packet when supplied by the
integrity-bound parent input; the prediction remains unchanged during
post-validation.

The summary reports every `REUSE` in the validity denominator, partitions that
denominator by validity, and separately counts invalid reuse. Its empirical
denominator includes only reuse decisions with stable parent and child
terminal outcomes. False reuse is the stable differing-outcome count divided
by that empirical denominator. Missing or unstable outcomes remain empirical
`UNVERIFIABLE`; they are not treated as trace gaps. Synthetic tests cover
equal and different stable outcomes under each of the three validity verdicts,
incomplete and unstable parent/child outcomes, and independent trace gaps.

The implementation does not collect or prove complete suite-level normalized
test-ID vectors across isolated executions. The controls establish only the
per-test synthetic semantics and arithmetic; no external project data was
accessed, and no scientific claim or protocol was changed.

## Synthetic decision-path result

At topic revision `7b475a6890a01a14871d5a37bc32d9f44117c886`, CI [49170546673](https://github.com/CentralInfraResearch/merkle-ci/actions/runs/49170546673) passed the new bounded synthetic positive/negative control: a byte-verified static closure and test-oracle closed-world receipt yield `REUSE` for an unchanged child; changing the imported source yields a pre-execution `RERUN`, followed by the expected failing child run. The test disables Python bytecode caching to ensure the rewritten source is executed. Earlier failures and their corrections are retained in [CIR-01-TRACER-ELIGIBILITY-001](../evidence/CIR-01-TRACER-ELIGIBILITY-001.md).

This does not change study readiness. The complete-trace assertion remains synthetic, the runtime tracer reports `UNVERIFIABLE` and `prediction_eligible=false`, and external-project collection, independent trace provenance, full cost instrumentation, and candidate-specific validation remain incomplete. Click measurement remains HOLD.

## P2.2 synthetic input construction (draft; not study-ready)

`tools/build_inputs.py` derives a DC-001 decision input from a pytest
collection report for a clean, exact-revision local synthetic Python project.
It independently verifies the generated pure-Python wheel's `py3-none-any`
tag, ZIP member inventory, `RECORD` byte digests and sizes, then compares
extracted member bytes. Source members, profile/configuration files, lockfiles,
dependency artifact bytes, and static-closure files are bound to Git blobs at
the pinned project revision. Dependency identity and digests must agree across
project declarations, `uv.lock`, the separate artifact lock, wheel metadata,
and the committed artifact bytes. Incomplete or contradictory inputs fail
closed before a decision-input file is emitted.

The resulting document is passed to the existing `predict()` function; the
predictor and accepted EXP-001/DC-001 protocol are unchanged. The builder is
restricted to a deterministic local synthetic wheel format, does not execute
installer/build hooks, and does not provide a general PEP 517 build or
dependency resolver. The collector trace remains `UNVERIFIED`, and generated
provenance always sets `prediction_eligible: false`. Synthetic REUSE/RERUN
controls do not establish study readiness or real-world dependency
completeness. The implementation and limits are detailed in
`CIR-01-P2.2-INPUT-BUILDER-001.md`; issue #4 remains open.
