# CIR-01 P2.5 — bounded trace-completeness feasibility record

**Decision:** NO-GO for measurement readiness.  
**Source baseline:** `merkle-ci` `0ddf1cafafd0e899b24b22c18cfdeb5b380ffd35`.  
**Protocol:** CIR-01-EXP-001 v1.2.0 and CIR-01-DC-001 v1.1.0; neither is changed here.  
**Scope:** local synthetic feasibility controls only. No candidate project, candidate test, outcome, commit-pair, or CI result was accessed or run.

## Decision basis

P2.5's first acceptance condition requires at least one test with runtime evidence that passes every unchanged DC-001 completeness gate. It was not met. A Python program successfully obtained wall and monotonic clock values while the selected `strace` clock syscall stream was empty, both in a direct run and in a bubblewrap namespace with network unsharing. This is compatible with a vDSO/user-space clock path, but the trace alone does not prove which path supplied the values. The control demonstrates that the current observer cannot use absence of a selected syscall as evidence that the clock was not read.

The result is a bounded-method feasibility failure, not a result about predictive reuse. No completeness attestation was created. We stopped without attempting to hide the gap, synthesize a receipt, or change the protocol, registered sample, or predictor. `trace_completeness` remains `UNVERIFIABLE`; prediction eligibility remains false.

The retained evidence consists of the original unfiltered trace, two filtered direct/bubblewrap clock-control outputs, their empty selected-syscall traces, the environment record, exact commands, and this control ledger. The original trace file's exact acquisition command and timestamp were not preserved and are explicitly `UNKNOWN`; it is not used as proof that no clock access occurred.

## Controls and interpretation

| Control | Raw record | Observation | Interpretation |
|---|---|---|---|
| Original direct capture | `raw/direct-clock-unfiltered-original.strace` | Three `getrandom` calls; no clock line in the retained bytes | Shows only the captured stream. Exact original command/time are UNKNOWN; not a completeness result. |
| Direct VDSO-clock probe | `raw/direct-vdso-clock.stdout.txt`, `raw/direct-vdso-clock.filtered.strace` | `time.clock_gettime(CLOCK_REALTIME)` and `time.monotonic_ns()` returned values; selected clock trace has 0 bytes | Negative observer control: successful clock access was not represented in selected syscall output. |
| Network-unshared bubblewrap probe | `raw/bubblewrap-vdso-clock.stdout.txt`, `raw/bubblewrap-vdso-clock.filtered.strace` | Same two clock APIs returned values under `--unshare-net`; selected clock trace has 0 bytes | Network unsharing did not make clock access observable to this selected syscall stream. It does not establish a general sandbox policy. |
| Setup error record | `raw/bubblewrap-setup.stderr.txt` | A prior attempted bind-mount setup failed with `Can't mkdir /evidence` | Collection/setup failure only; excluded from the control result. |
| Existing synthetic blind-spot control | `tests/test_runtime_trace.py::test_module_import_preopened_fd_and_clock_calls_are_declared_blind_spots` at the source baseline | Executes pre-opened-FD read, mmap, clock calls, and spoofed audit event; asserts declared blind spots and `prediction_eligible == false` | Source-level control exists. It is not a full runtime-completeness pass. |

The first P2.5 criterion failed, so this iteration stopped. Child-process trees, shared fixtures, inherited descriptors, mmap-consumed bytes, entropy, policy-blocked resources, and test-by-test data attribution were not newly claimed complete. The existing code lists these as permanent gaps (`tools/runtime_trace.py`); that declaration is a limitation record, not evidence that all cases have been exhaustively tested.

## Exact reopening conditions

Reopen P2.5 only when all of the following are available without changing the accepted protocol or registered sample:

1. The owner has resolved the EXP-001 v1.2.0 acceptance-record discrepancy through an authenticated decision tied to the exact protocol digest. Until then, no candidate measurement is authorized.
2. A bounded synthetic harness identifies every allowed input source and either binds its exact consumed bytes/events to a test and immutable environment, or blocks it and records the denial policy. Unobservable classes yield `UNVERIFIABLE`.
3. The clock control passes both positive observation and negative/blocking controls, including vDSO-backed reads; successful reads cannot disappear merely because they avoid syscalls.
4. Equivalent explicit controls cover child processes and detached descendants, shared fixtures, inherited file descriptors, mmap consumption, entropy, and policy-blocked network/filesystem inputs. Each control must show the expected fail-closed classification.
5. At least one real synthetic test run has a machine-checked, test-attributed, complete bounded trace and passes every unchanged DC-001 completeness gate. No synthetic completeness attestation may be substituted for evidence emitted by the actual collector.
6. Relevant-input mutation yields `RERUN`; a proven irrelevant-input mutation can yield `REUSE`; every unsupported or incompletely bound class yields `UNVERIFIABLE`. Decision inputs are sealed before child execution and post-decision validation remains separate.
7. Raw evidence, command, tool/environment versions and verifier outputs are digest-bound; independent review can reconstruct the result from these files.

If criterion 5 cannot be demonstrated with the bounded model, retain NO-GO and keep the affected class `UNVERIFIABLE`; do not widen the claim or amend the protocol within this work package.

## Concept only: enforced dependency contract

An alternative research direction could define a deliberately narrow execution contract in which all permitted test inputs are declared and mounted through an enforcing broker or hermetic runner. The contract would enumerate file/artifact reads, process creation, clock and entropy services, network policy, shared fixture setup, and descriptor inheritance. The collector would bind broker decisions and consumed bytes to test IDs. Anything outside the declared boundary would be denied or make the decision `UNVERIFIABLE`.

This is a concept, not an implemented solution or evidence that the current protocol can be satisfied. It may trade coverage of unrestricted Python behavior for enforceability within a restricted test profile, and would require a separately reviewed design before any protocol amendment. It does not authorize implementation, candidate access, or sample changes.

## Claim and scope boundary

No scientific claim status changes. CIR-01-C001 remains `proposed`. The feasibility controls do not establish safety, utility, speedup, or external validity. External measurement and Factory integration remain HOLD.

## Files

- `raw/` — retained raw command outputs and trace bytes.
- `records/commands.json` — exact commands where preserved and command provenance status.
- `records/environment.json` — environment details, with unknown acquisition fields kept explicit.
- `records/controls.json` — machine-readable control outcomes and interpretation.
- `records/SHA256SUMS` — SHA-256 of every raw and record file except this manifest itself.
- `owner-decision/CIR-01-EXP-001-v1.2-owner-decision.md` — unsigned decision record for owner completion; it is not an approval.

