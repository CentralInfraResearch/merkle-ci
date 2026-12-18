# CIR-01-DC-001 synthetic conformance package

**Purpose:** implementation and synthetic-control evidence for the preregistered
per-test dependency-closure mechanism. This package does not report a Click or
other external-project measurement.

## Frozen specifications

- Protocol: `CIR-01-EXP-001 v1.2.0`
- Algorithm: `CIR-01-DC-001 v1.1.0`
- Specification source revision: `1b848a77b0d19265e0bc80fad84e755895f6d878`
- Protocol SHA-256: `647c73dc608fc572137f76420078266ee0ad1e6423de60da4cf9da71733b45c6`
- Algorithm SHA-256: `10b126a7e63552640f6218ba49d9796458afe0f269ef6cb89e662205745c2e43`

The two accepted specification files were byte-compared with that source
revision. Neither file is changed by this PR. No external-project source,
tests, results, candidate CI, or commit-pair outcomes were accessed or run.

## Reproduction

Use Python 3.13.7 and the pinned test dependencies from
`.github/workflows/research-integrity.yml` (pytest 8.4.2; iniconfig 2.1.0;
packaging 25.0; pluggy 1.6.0; pygments 2.19.2). From the repository root:

```sh
PYTEST_DISABLE_PLUGIN_AUTOLOAD=1 PYTHONDONTWRITEBYTECODE=1 \
  python -m unittest -v \
  tests/test_dc_001.py tests/test_verified_synthetic_reuse.py
```

The test files construct temporary synthetic source trees and synthetic
evidence records. The integration control executes only its generated
one-test fixture. It does not invoke an external candidate project.

At the implementation work session, the focused run used Python 3.14.4 with
the same pinned pytest dependency versions and reported **24 tests, 24 passed**.
The first attempt was blocked before the synthetic fixture ran because pytest
was absent from the interpreter; after installing the pinned test dependencies
in a temporary environment, the rerun passed. The repository's hosted CI uses
the pinned Python 3.13.7 environment and is the acceptance runtime for this PR.

## Requirement-to-control map

| Protocol / issue requirement | Synthetic control | Expected and observed behavior |
|---|---|---|
| Per-test `REUSE`, `RERUN`, `UNVERIFIABLE` | `test_selective_reuse_and_whole_wheel_digest_is_provenance`; incomplete trace/evidence/wheel controls | Unchanged test can REUSE; affected test RERUN; unsupported or incomplete input UNVERIFIABLE |
| Selective reuse for disjoint tests | `test_selective_reuse_and_whole_wheel_digest_is_provenance` | Irrelevant `q` change leaves `p` REUSE and predicts `q` RERUN |
| Relevant source/module change | `test_verified_static_closure_reuses_then_changed_dependency_reruns` | Decision is sealed as RERUN before the synthetic child fixture runs; that fixture then fails on the changed value |
| Shared configuration/profile/lock change | `test_shared_profile_and_suite_changes_rerun_each_affected_test`; `test_global_lock_change_reruns_affected_suite` | Each affected test is RERUN |
| Deterministic pre-child packet | `test_prediction_deterministic` | Canonical packet bytes and SHA-256 are stable for identical inputs |
| Do not overwrite a sealed decision packet | `test_prediction_output_is_created_once_and_not_overwritten` | Second create at the same path fails; original packet bytes remain unchanged |
| Decision and child validation separation | `test_child_validation_is_postdecision_and_separate`; `test_child_result_or_trace_fields_are_rejected_before_prediction` | Prediction API has no validation parameter; child result/trace fields make input UNVERIFIABLE; post-validation does not mutate prediction |
| Child trace detects omitted input classes | `test_child_trace_exposes_each_preregistered_omitted_input_class` | Omitted file, subprocess, clock, entropy, or network input downgrades reuse validity to INVALID; sealed REUSE prediction remains unchanged |
| Exhaustive wheel provenance and member mapping | generated-member, incomplete inventory, byte mismatch, and missing-reference tests | Valid mapped members are fingerprinted; incomplete, mismatched, or referenced-unmapped members fail closed |
| Missing parent binding and trace gaps | `test_missing_prechild_binding_for_parent_input_is_unverifiable`; `test_trace_gap_fails_closed_per_child_test` | UNVERIFIABLE |
| Failed parent-test handling | `test_complete_prior_failure_is_reused_only_as_failure` | Complete FAILED parent evidence may only agree with a FAILED child; PASSED child is FALSE_REUSE |
| Packet tampering | `test_prediction_packet_tampering_is_rejected` | Validation rejects digest mismatch |
| Separate decision and validation costs | `test_cost_ledger_requires_unique_edges_and_sealed_reuse_binding` | Decision categories, validation seconds, and full-suite cost remain separate; duplicate, missing, or incorrectly bound rows are rejected |
| Unsupported static dependency cases | resolver tests for dynamic imports, runtime-sensitive imports, unknown imports, and unbound file reads | Resolver marks unsupported; favorable reuse is not issued |

The focused synthetic command reported **24/24 PASS**. This count includes the
synthetic integration control. The wider repository CI is separately reported
by the exact-HEAD GitHub Actions run linked from the draft PR.

## P2 protocol-conformance correction: independent post-validation axes

At the prior draft HEAD, `validate_prediction` coupled evidence validity to
outcome evaluation: an absent/incomplete trace prevented empirical comparison,
and a trace mismatch forced the empirical result to `UNVERIFIABLE`. That did
not implement EXP-001 v1.2.0's separate validity and empirical axes. The
correction changes only the implementation and synthetic validation schema;
the accepted protocol, sealed prediction packet, original preregistered
prediction, and claim status remain unchanged.

Validation schema v2 represents three child trace runs separately from three
terminal-result runs. For each `REUSE`, validity is `VALID` only when all three
trace records are complete and equal the sealed dependency closure; a
demonstrated omitted/different dependency is `INVALID`; a missing or incomplete
trace without a demonstrated mismatch is `UNVERIFIABLE`. Independently,
empirical evaluation compares the three parent terminal outcomes carried in
the sealed prediction packet against the three child terminal outcomes.
Exactly three present, well-formed runs with one repeated terminal status are
stable. Missing/incomplete or disagreeing runs are empirical `UNVERIFIABLE`,
with reasons distinct from trace gaps. Stable equal outcomes are `AGREEMENT`;
stable different outcomes are `FALSE_REUSE`, including when the independent
validity verdict is `INVALID` or `UNVERIFIABLE`.

The protocol denominators are implemented directly: the validity denominator
is every predicted `REUSE`, partitioned into `VALID`, `INVALID`, and
`UNVERIFIABLE`; the empirical denominator is `REUSE` cases with stable parent
and child outcomes (`AGREEMENT` plus `FALSE_REUSE`); and false-reuse rate is
`FALSE_REUSE / empirical denominator`. Invalid reuse is reported separately
as the `INVALID` validity count over all predicted `REUSE` decisions. Unstable or missing outcomes remain
outside that empirical denominator and are counted as empirical
`UNVERIFIABLE`. Tests include all six combinations of validity
(`VALID`/`INVALID`/`UNVERIFIABLE`) and stable equal/different outcomes, plus
independent incomplete/unstable parent and child results, incomplete traces,
and an aggregate where an `INVALID` but empirically stable mismatch still
counts as false reuse.

After this correction, `PYTEST_DISABLE_PLUGIN_AUTOLOAD=1
PYTHONDONTWRITEBYTECODE=1 /tmp/cir-p2-venv/bin/python -m pytest -q
tests/test_dc_001.py` reported **26 passed**. `python3 -IB tools/validate.py`
also passed. A local full `unittest discover -s tests` run reported 55 passed
and one environment-dependent failure: the host's OS-trace bridge returned
`UNVERIFIABLE` where that control requires `CAPTURED_SYNTHETIC`. The assertion
was not weakened; hosted CI remains required.

This remains a synthetic per-test evaluator. It does not collect or prove the
complete suite's normalized test-ID vector across three isolated executions;
therefore these controls validate the per-test protocol semantics and
denominator arithmetic, not study readiness or real test stability. The
accepted protocol files and their pinned digests above are unchanged.

An additional local `unittest discover -s tests` run reported 52/53 passing;
the existing `test_trace_prediction_bridge` control failed because this host's
synthetic OS-trace capture returned `UNVERIFIABLE` rather than
`CAPTURED_SYNTHETIC`. This is retained as an environment-limited failure; no
assertion was weakened. The hosted workflow runs this control on its pinned
Ubuntu 24.04 runner and must pass for PR acceptance.

## Cost interpretation

The control verifies schema completeness, packet binding, category summation,
and the separation of pre-decision decision cost from post-decision validation
cost. Values used in this test are synthetic. No runtime cost, avoided cost,
utility, speedup, or effectiveness result is claimed. Actual cost
instrumentation and the preregistered three-run candidate baselines remain
unimplemented/unmeasured and are not part of this synthetic package.

## Scope and limitations

- This implementation is a fail-closed synthetic decision engine, not a
  study-ready collector or proof that real-world dependency traces are complete.
- Input manifests and wheel-member inventory are caller-supplied. The engine
  validates their internal bindings but does not independently inspect a real
  wheel archive or installed environment; this limitation remains explicit.
- Static closure supports a conservative Python subset. Unsupported imports,
  runtime inputs, and reflection do not yield a favorable reuse decision.
- The post-validation omission controls establish the evaluator's downgrade
  behavior for synthetic records. They do not prove that a real tracer observes
  every file, subprocess, clock, entropy, or network dependency.
- Exclusive packet creation prevents accidental replacement at the output
  path; the digest detects content changes. This is not a claim of immutable
  storage or authenticated time.
- No real candidate tests, results, candidate CI, or commit-pair data were
  executed or inspected. The synthetic result does not promote CIR-01-C001,
  establish study feasibility, or demonstrate measured utility.

## Frozen implementation identity

The implementation freeze for this package is the full Git commit SHA of this
PR's exact reviewed HEAD. File SHA-256 digests for `tools/dc_001.py`,
`tests/test_dc_001.py`, `tests/test_verified_synthetic_reuse.py`, this package,
and the CI workflow are recorded in the PR review evidence after the signed
commit is created. The deterministic reproduction command above is part of the
freeze record.
