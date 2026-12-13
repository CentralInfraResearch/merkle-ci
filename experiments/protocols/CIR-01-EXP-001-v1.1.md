# CIR-01-EXP-001 — External evidence-validity protocol v1.1.0

**Prospective case:** CIR-05-CASE-004  
**Initial registration:** [research-core issue #6](https://github.com/CentralInfraResearch/research-core/issues/6)  
**Amendment:** pre-outcome response to PROTOCOL-REVIEW-001; see [review record](../../reviews/CIR-01-EXP-001-PROTOCOL-REVIEW-001.md).  
**Base:** [v1.0.0 draft](CIR-01-EXP-001.md), preserved unchanged.  
**Study stage:** protocol correction only; no candidate tests/results or confirmatory measurements.  
**Topic/claim:** CIR-01 / CIR-01-C001 remains `proposed`. **Environment:** B. **Factory:** HOLD.

## Change record and reason

The first draft preserved only a whole-repository closure. Review identified that this is a useful conservative reference but weakly tests selective evidence reuse: any tracked change, including docs, invalidates the suite fingerprint. V1.1.0 therefore retains that reference and adds a separately pinned per-test dependency closure method.

The amendment also makes dependency-completeness evidence operational, prevents UNVERIFIABLE reuse from counting as accepted utility, narrows the baseline to the configured default suite, pins dependency/build inputs per revision, and reconciles failed-but-complete test runs with reuse semantics. No outcomes have been inspected, no pairs selected, and the sample rule is unchanged. This draft amendment itself still requires owner protocol acceptance.

## 1. Study question and treatment arms

For the fixed, pinned Click history and one Linux/CPython 3.13 profile, compare each closure decision with a separate full configured-suite rerun, while independently adjudicating whether prior per-test evidence was valid to reuse.

- **Reference arm:** CIR-01-CC-001 v1.0.0, whole-repository closure, raw SHA-256 `334aa914a0faea62feb0b5d859f46fc4c438e7a79a61ec0aefde7108a134ca96`. Any tracked file/tree, suite or profile change yields RERUN. This remains a conservative reference, not the primary test-dependency treatment.
- **Primary arm:** CIR-01-DC-001 v1.0.0, per-test static-plus-observed dependency closure, raw SHA-256 `a81384ada6c65fd1f31a2e6a832cfff5e755c8c53b48b3ce7519f5553c559c07`. A tracked file outside a test's complete closure can leave that test eligible for REUSE. Unknown/incomplete dependencies remain UNVERIFIABLE. The algorithm can produce selective reuse by construction, but the selected sample may produce none; no pair replacement or result-based tuning is allowed.

Both arms run on the identical preregistered commit-pair list. Report per-test decisions and pair-level summaries. A pair has reuse only if one or more matching test IDs receive REUSE; record partial reuse and rerun counts explicitly.

## 2. Registration, candidate, and historical evidence

The initial issue was created before project selection. The candidate frame/rule was recorded in the issue comment at 2026-12-13T13:17:46Z, before outcome inspection. The frame is lexical: `pallets/click`, `psf/requests`, `pytest-dev/pytest`; choose the first structural match only.

Candidate remains [pallets/click](https://github.com/pallets/click), exact revision `656c391b60c93f2cb052967f7e9c66a8d678900d`. The selection relied on public repo metadata, pyproject, uv.lock and CI workflow metadata only. Candidate code tests, CI outcomes, issue failure history and closure outputs have not been inspected or executed. Do not replace the candidate.

The reported historical CIC totals (113 commit pairs, 29,096 test executions, 280,589 mutation results) remain participant-reported exploratory data. Their primary artifacts, units and reproducibility were not found in the bounded search; do not pool with this study or use to tune the protocol.

## 3. Project baseline and exact test scope

The study baseline is the complete **configuration-selected default pytest test set** in the pinned Linux/CPython 3.13 tox profile—not every test file or every supported project configuration. Click's committed pytest setting `addopts = "-m 'not stress'"` excludes stress-marked tests by default. Record all collected test IDs, selected IDs, deselected stress IDs/count, plugins, and pytest configuration at each revision. Stress tests are outside the registered outcome scope; no claim is made about them.

Use the documented locked tox workflow with `TOX_ENV=py3.13`, in serial mode with xdist disabled. Freeze the exact command, interpreter patch, OS/container digest, architecture, tool versions, environment allowlist, locale, timezone, network and random policies before outcomes. The full selected suite runs three times per parent and three per child in fresh, isolated copies, using the same profile. A revision's result vector is stable only if all three runs have the same complete selected test-ID set and terminal per-test outcomes.

### Revision-specific dependency and build inputs

For each parent and child, use that revision's own committed `uv.lock`; never apply the child lock to its parent. Record raw-file SHA-256 and validate each lock with the frozen resolver. Build-system inputs are not assumed covered by `uv.lock`: before outcomes, create a separate revision-specific, hash-pinned build lock covering every PEP 517 backend/build requirement and resolved artifact. Record the resolver/version, sources and hashes, package build command, wheel digest and installed artifact digests. Resolve locks before test execution, then run with network disabled. If any build/runtime input remains floating, missing, or unhashable, affected tests are UNVERIFIABLE and the study stops if the profile cannot be made reproducible. A lock/build-lock/artifact change is a global dependency input and forces RERUN for every affected test.

## 4. Pair population and deterministic selection

Unchanged from v1.0.0: first-parent history ending at the pinned Click revision; child committer timestamps from 2026-06-10T00:00:00Z to the pinned tip. Traverse backward; mechanically select the first 30 consecutive non-merge parent→child edges with available commit/tree objects. Skip and log merge commits. Do not inspect diffs, test source/outcomes, CI status or closure decisions to select. If fewer than 30 exist, use all; no extension, replacement, or result-based eligibility. Publish full ordered SHAs, selection script/version, screened/skipped edge ledger and digest before any closure/test processing.

For each edge, test IDs present at both revisions are decision candidates. Child-only IDs are RERUN because there is no prior evidence; parent-only IDs are retired and recorded without a child decision. Do not infer cross-revision identity for renamed or parameterized IDs after outcomes.

## 5. Operational evidence-completeness procedure

The primary DC-001 algorithm and the independent validity assessment use the procedure in [CIR-01-DC-001.md](CIR-01-DC-001.md). Each dependency is classified:

- `PINNED`: exact bytes/artifact/profile digest is included in the test fingerprint.
- `BLOCKED`: the input is denied by a recorded identical policy at both revisions; denial is observed.
- `OBSERVED`: input access is seen but not completely bound; forces UNVERIFIABLE.
- `UNKNOWN`: access inventory, static resolution, or tracer coverage is incomplete; forces UNVERIFIABLE.

A test can receive `VALID` only if all six machine-checkable DC-001 completeness gates pass: complete static resolution for the supported subset; complete process-tree tracing; all reads/inputs PINNED or BLOCKED; static/runtime inventories reconcile; revision-specific dependency and build locks are complete; and the targeted resolver/tracer conformance controls pass. Unresolved dynamic imports, reflection, eval/exec, custom hooks, unknown plugins, trace gaps, uncontrolled clock/entropy, untracked reads or undeclared subprocess inputs stay UNVERIFIABLE. A known omitted or changed dependency is INVALID.

Reviewers inspect the generated source graph, trace coverage, input classification, digests and controls. Reviewer agreement is not a completeness criterion and cannot promote an incomplete packet. Verdict meanings are bounded to the declared profile and supported analysis; they are not proof for other environments or all unexecuted program paths.

## 6. Prior evidence and failed runs

Prior evidence must bind parent commit, test node ID, DC/CC fingerprint, suite/profile digests, exact command, complete test-ID set, per-test terminal statuses, raw result artifact digest and process termination record.

A normal pytest completion with exit 0 or exit 1 is complete evidence when collection succeeded and every selected test has a terminal status. Exit 1 may represent assertion failures; a matching test's `FAILED` result can be reused only as evidence of that same failure and only when all closure gates pass. It is never a pass. Interrupted/timeout/signal runs, collection errors, internal/usage errors, no-tests-collected, missing result records or incomplete artifacts are not reusable; decisions are UNVERIFIABLE. This supersedes v1.0.0's broader “successful prior evidence” wording for this amended draft; v1.0.0 remains preserved.

## 7. Separate empirical and validity outcomes

**Empirical agreement:** compare each reused test's stable parent and child outcomes from the three full baseline runs. Identical complete per-test outcomes = empirical agreement; any stable difference = empirical false reuse; an unstable vector = empirical UNVERIFIABLE. Preserve pass/fail/skip/xfail/xpass/crash/timeout distinctions.

**Validity:** independently grade each reused per-test record as VALID, INVALID or UNVERIFIABLE from the predeclared completeness gates, without exposing child outcome vectors to validity reviewers. A matching rerun cannot upgrade INVALID/UNVERIFIABLE evidence. Record the validity verdict and empirical verdict as separate fields.

- **False reuse:** a REUSE decision with stable parent/child result difference, regardless of validity verdict; report pair and test counts.
- **Invalid reuse:** REUSE with INVALID validity verdict, even if outcomes happen to agree.
- **Unnecessary rerun (empirical):** RERUN for a matching test ID where both stable outcomes are identical; report validity separately. New/retired test IDs are not unnecessary-rerun cases.
- **Closure cost:** per-test and pair wall/CPU time, input bytes, tracked/closure entry counts, peak memory where available; three fresh repeats, identical decision/fingerprint required; report raw values and median against same-profile full-suite runtime.
- **UNVERIFIABLE:** missing/unknown dependency, unproven completeness, unstable outcome, profile gap, unsupported construct or incomplete evidence. Keep reason and denominator; never coerce to a favorable category.

## 8. Controls, comparison and interpretation

Run the CC-001 and DC-001 positive/negative controls from their pinned specifications in temporary fixtures before study pairs. Add DC controls demonstrating selective reuse for a disjoint test, invalidation of only tests whose known closure changed, shared-config/lock invalidation across affected tests, and UNVERIFIABLE for an untracked read or tracer gap. Any failed control blocks the study.

Full rerun comparator is a separately reviewed harness that does not import closure code. Seal closure output before revealing test outcome vectors. It normalizes results from the complete configured-default suite. The three-run profile is the ground truth only for this candidate/profile and is not an independent replication by another team.

Report raw counts/denominators separately for both arms. At least **three distinct commit pairs** must each contain one or more REUSE decisions that are both **VALID** and **empirically evaluable with matching stable outcomes** to meet the preliminary utility condition. UNVERIFIABLE REUSE does not count. Also require zero empirical false reuse and zero INVALID reuse across all evaluable decisions. If there are fewer than 20 interpretable pairs, more than 20% of pairs are UNVERIFIABLE, or more than 20% of reuse decisions are UNVERIFIABLE, report feasibility-limited and make no effectiveness conclusion. Never use exact binomial intervals that assume independent tests/pairs.

One reproducible false reuse or INVALID reuse falsifies scoped safety for the affected arm. Fewer than three valid/evaluable reuse-bearing pairs means utility was not demonstrated, not that no closure method can work. No population/general causal claim follows.

## 9. Amendment and stop rules

No candidate tests, closure decisions, baseline outcomes, or confirmatory measures may begin until the owner accepts the revised protocol after critical review. The previous v1.0.0 draft and the four findings are preserved.

Before outcome access, any further change requires a separately versioned amendment with rationale, affected clauses and bias analysis, plus review and owner acceptance. After outcome access, do not tune the protocol; any necessary change starts a new protocol version and separately selected sample, and prior work becomes exploratory.

Stop/HOLD if candidate or profile fails, exact dependency/build locks cannot be produced, static/dynamic completeness controls fail, any trace gap prevents VALID decisions, or required artifacts are missing. Do not alter C001 or add evidence/review refs in this PR. No Click tests or CI outcomes have been inspected or run; no commit pairs have been selected; measurements remain NOT STARTED.