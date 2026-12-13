# CIR-01-EXP-001 — External evidence-validity protocol

**Case:** CIR-05-CASE-004 · **Topic/claim:** CIR-01 / CIR-01-C001  
**Registration:** [research-core #6](https://github.com/CentralInfraResearch/research-core/issues/6)  
**Stage:** protocol/candidate preparation only · **Environment:** B · **Scientific status:** proposal  
**Claim:** remains `proposed` · **Measurements:** prohibited until owner acceptance · **Factory:** HOLD

## Scope and separation

This is one prospective external-project study, not a model benchmark or general claim. Keep historical CIC engineering measurements, this prospective study, and later scientific interpretation as separate records. Empirical result agreement and validity of evidence reuse are independent outcomes: a matching rerun does not justify reuse if its preconditions were unsupported.

### Historical CIC figures and provenance status

The participant account reports **113 commit pairs, 29,096 test executions, and 280,589 mutation results**. These remain exploratory, participant-reported figures. At preparation, the reviewed Merkle CI main tree (`5c79af3a6c1d7141efcd91c872279240a2ed1ce4`) has only README placeholders under experiments/evidence/artifacts/counterexamples. Bounded exact-number searches in this workspace and GitHub code search did not locate source datasets or runner. This does not prove no source exists elsewhere.

Unknown/unverified: source repo/revision, pair list and unit definitions, script/algorithm versions, relation between counts, mutation semantics, environment, exclusions, raw logs, and independent reproducibility. “Mutation results” is not assumed to mean unique or killed mutants. Do not pool these totals, use them to select/tune the study, or cite them as validated support for C001. If primary records surface, append a separately versioned provenance addendum without rewriting this record.

## External project selection

The registration issue was created before project selection or test execution. An issue comment fixed a lexical candidate frame and structural-only selection rule before inspecting test sources, outcomes, CI results, failures, or closure decisions: `pallets/click`, `psf/requests`, `pytest-dev/pytest`. Select the first eligible project; do not broaden/reorder the frame after outcomes.

**Selected:** [pallets/click](https://github.com/pallets/click), exact source revision `656c391b60c93f2cb052967f7e9c66a8d678900d` (main at selection; 2026-12-10). Public, BSD-3-Clause, Python; tracked `pyproject.toml` declares pytest/test path and a stress marker, `uv.lock` is committed, and `.github/workflows/tests.yaml` documents a test workflow. Structural source evidence: pyproject Git blob `6d04911a2bec6f1245dc85a187e770c2e8b0bd03`; uv.lock blob `54eda98dd5067f4242f91e0c6f1c9cba2c436cb8`; workflow blob `fb8dd8e905b8da2e819e03531e16798b8544bfaa`. No test source, test outcome, CI-run result, issue failure history, or closure decision was inspected/executed for selection. Popularity is not a criterion. Pinning the candidate does not guarantee feasibility.

**Include only** a public, non-archived external repository with recognized open-source license, versioned history, explicit Python/pytest suite, committed dependency lock, and documented reproducible test workflow. **Exclude only before outcomes** if these structural criteria fail, all tests require unavailable secrets/privileges, or the pinned history is unavailable. Log reason/evidence. Never exclude for failures, inconvenient runtime, or closure result. No replacement candidate after outcomes.

## Pair selection and accounting

Population: first-parent history ending at the pinned Click SHA; child committer timestamps from 2026-06-10T00:00:00Z to the pinned tip. Traverse backward from tip. Select the first **30 consecutive non-merge parent→child edges** with both Git objects available. This is mechanical: do not inspect diffs, test source/outcomes, CI status, or closure results to select. Skip multi-parent merge commits and log each skip. If fewer than 30 exist, use all; no extension or replacement.

Before any closure/test run, publish ordered full parent/child SHAs, selection script/version, screened/skipped edge list, and a digest. Every later failure, missing object/input, unsupported dependency, failed collection or execution stays in the ledger as an exclusion with reason or `UNVERIFIABLE`; never replace it.

## Frozen algorithm and profile

Use **CIR-01-CC-001 v1.0.0**, [normative algorithm](CIR-01-CC-001.md), raw-file SHA-256 `23cdcd177beb9a5df000342a02f7b1cf0eeb700cf68cff0f862f578643bb9a16`. It is an intentionally conservative whole-repository closure, not the existing `tools/check_core.py`, which only verifies pinned Core dependency integrity/provenance.

The algorithm fingerprints all tracked file paths/modes/bytes plus suite and execution profile. Any tracked tree or profile change yields `RERUN`; missing, malformed, unsupported, or unknown inputs yield `UNVERIFIABLE`; `REUSE` requires complete, successful, integrity-checked prior evidence and identical fingerprints.

Before study outcomes, separately review and freeze an executable implementation with full commit SHA, implementation-file SHA-256, runtime, and conformance-test digest. The conformance vectors must include every protocol control below. Do not alter it after outcomes are visible within this protocol version.

Freeze exact OS/container image digest and architecture; interpreter, Git, uv, tox, pytest versions; dependency lock digest; test command; environment allowlist/values; locale, timezone, network and random-seed policy. Use the candidate's committed lock and documented Linux CPython test workflow. Freeze a supported CPython 3.13 patch/runtime image. Use the workflow's locked tox invocation with `TOX_ENV=py3.13`; record the exact command. No floating image or unlocked resolution. If unavailable, affected pair is `UNVERIFIABLE`; do not silently substitute.

Prior evidence must bind full source SHA, closure/suite/profile digests, command, normal exit, complete test IDs, raw result artifact digest and completion time. Dirty/sparse checkout, absent objects, unverified LFS payload, gitlink, unsupported object, or unresolved hidden dependency fails closed.

## Independent outcomes

### Empirical result agreement

For each pair run the complete suite three times at parent and three at child, in fresh isolated checkouts/containers and without shared test-result caches. Let `b` be the low bit of the first byte of SHA-256(UTF-8(`CIR-01-EXP-001/order/` + parent SHA + `/` + child SHA)). If `b=0`, run P,C,P,C,P,C; if `b=1`, run C,P,C,P,C,P. Record all runs. Compare normalized per-test IDs and terminal outcomes, not only exit codes. A revision is stable only if all three runs have the same complete ID set and per-test outcomes; otherwise pair agreement is `UNVERIFIABLE`. Preserve failure, skip, xfail, collection error, crash and timeout distinctly.

Seal the closure decision before revealing baseline outcome vectors to validity reviewers.

### Evidence validity

Reviewers receive provenance and closure inputs with child outcomes concealed:
- `VALID`: prior evidence integrity/completeness established; required inputs complete; suite/profile identical; no known or unresolved dependency outside closure; decision follows frozen semantics.
- `INVALID`: demonstrable false precondition, omitted/changed known dependency, incomplete/corrupt prior evidence, or decision contradicts semantics.
- `UNVERIFIABLE`: completeness or dependency behavior cannot be established.
Two reviewers decide independently; unresolved disagreement is `UNVERIFIABLE`. Record roles, decisions and reasons. This is not independent scientific replication. A matching rerun cannot upgrade INVALID/UNVERIFIABLE to VALID.

## Metrics

Report pair/test counts, numerators, denominators, exclusions, and UNVERIFIABLE reasons; never collapse into one accuracy score.

- **Empirical false reuse:** REUSE but stable parent/child vectors differ for any test. Unstable vectors are UNVERIFIABLE, not matches.
- **Invalid reuse:** REUSE with validity verdict INVALID, reported separately even if outcomes match.
- **Unnecessary rerun (empirical):** RERUN where both vectors are stable and identical. This is observed redundancy only; report validity alongside it.
- **Closure cost:** wall/CPU time, input bytes, tracked entry count, peak memory where available. Run closure three times in fresh copies; require identical decision/fingerprint; report all and median against same-profile median full-suite runtime.
- **UNVERIFIABLE:** required evidence, precondition, stable vector, or dependency fact cannot be established. Keep reason; never coerce to pass/reuse/rerun.

Report reuse/rerun/unverifiable counts, false-reuse and invalid-reuse rates, unnecessary-rerun rate, closure/full-suite cost ratio and exact denominators. Report per-pair and aggregate raw counts with denominators. Do not calculate binomial intervals that assume independent tests/pairs; this one-project study is descriptive and makes no population inference.

## Baseline and controls

The full baseline is all tests at both revisions, three executions each, under frozen profile, fresh containers, no shared caches. A separate harness must not import/call closure code. Preserve raw stdout/stderr, exit status, test IDs, machine-readable outcomes, profile, and artifact digests. A separately reviewed comparator calculates vector equality without reading closure output. This is a technical comparison, not replication by another research team.

Before study pairs, validate implementation on temporary fixtures (controls excluded from sample):
1. Same tree/suite/profile plus valid complete evidence → REUSE.
2. One tracked source-byte change → RERUN.
3. Mode, rename, test config, lock, or workflow change → RERUN.
4. Same tree but changed interpreter/profile digest → RERUN.
5. Corrupt/missing prior digest, incomplete tests, failed collection, dirty/sparse tree, unsupported submodule/LFS → UNVERIFIABLE.
6. Dynamic/unknown dependency or uncontrolled network/clock/random/subprocess input → UNVERIFIABLE.
7. Duplicate/non-NFC manifest keys, malformed digest, noncanonical manifest → UNVERIFIABLE.
8. Mutants ignoring tree, profile, lock, or evidence digest changes must be killed by their corresponding control.

Record control source, expected/actual output, implementation revision, command and raw artifact digest. Any control failure blocks study start.

## Nondeterminism, environment, and hidden dependencies

Do not discard flaky tests or failing pairs. Three inconsistent runs make the affected empirical vector UNVERIFIABLE; preserve records and do not rerun selectively to obtain a preferred outcome. Supplemental diagnosis is exploratory and separate.

Any material profile mismatch forces RERUN under the algorithm; inability to reproduce it makes the pair UNVERIFIABLE. Tests reading undeclared files, external services, clock, entropy, host state, Git history, plugin discovery, or subprocess inputs are outside closure unless blocked or captured with digests. Known changed dependencies invalidate reuse; unobservable dependencies make validity UNVERIFIABLE. A static file closure is not proof of complete runtime dependence.

## Falsification, thresholds, and amendments

One reproducible empirical false reuse or one INVALID reuse falsifies the scoped safety proposition. Preserve every counterexample; do not average it away.

Predeclared preliminary utility condition: at least three eligible REUSE decisions, zero empirical false reuse, zero INVALID reuse, and median closure cost below median full-suite runtime. Otherwise utility is not demonstrated in this sample. Fewer than 20 interpretable pairs or >20% UNVERIFIABLE makes the study feasibility-limited and bars an effectiveness conclusion. This descriptive single-project study supports no general population or causal claim.

This draft is not accepted. No measurement starts until owner acceptance after critical review. Before outcomes, any necessary amendment is a separately versioned change with rationale, affected clauses and bias analysis, followed by review and owner acceptance; preserve old versions. After any outcome is seen, do not amend to improve results. Necessary post-outcome change requires a new protocol and separately selected sample; prior work becomes exploratory. Stop/HOLD if eligibility, implementation, controls, profile, or required artifacts fail. Do not update C001 or add evidence/review links in this PR.

## State at draft

Registration and structural candidate selection recorded. Algorithm semantics fixed; executable implementation not yet prepared/frozen. Candidate tests and CI outcomes were not inspected or executed. Confirmatory measurements **NOT STARTED / PROHIBITED pending acceptance**. CIR-01-C001 remains `proposed`; Factory HOLD.
