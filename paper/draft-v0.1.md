# CIR-01 — Test Evidence Validity: design, implementation, and evidence

**Working manuscript v0.5 · 2026-12-13**  
**Claim:** CIR-01-C001, proposed. **Results:** none from the registered confirmatory study. **Not peer reviewed.**

## Abstract

This manuscript frames a study of whether content-addressed dependency closure can conservatively determine when prior test evidence remains applicable after a source revision. The accepted protocol compares full reruns, a whole-repository content-addressed reference (CC-001), and a predictive per-test closure method (DC-001). The protocol requires predictions to be sealed before child tests execute, followed by independent full-suite validation. The study distinguishes empirical outcome agreement from the validity of reusing prior evidence and counts all decision costs. A bounded synthetic CI control now exercises both a reuse and a changed-dependency rerun decision under a test-supplied closed-world receipt. It does not establish complete or authenticated runtime evidence. No confirmatory Click outcomes, commit-pair selections, or measurements are reported here. The claim remains proposed.

## Research question and claim

**Question:** Can content-addressed dependency closure conservatively determine whether prior test evidence remains applicable?

CIR-01-C001 is a proposed claim, not a result. Relevant failure cases include false reuse, unnecessarily repeated tests, incomplete closure evidence, and decision costs that exceed the avoided execution cost.

## Study design

The accepted prospective protocol, CIR-01-EXP-001 v1.2.0, defines a fixed external candidate and sample rule. It compares:
1. Full configured test-suite reruns.
2. CC-001, the conservative whole-repository content reference.
3. DC-001, predictive per-test closure with a sealed pre-child decision packet and separate post-decision validation packet.

The baseline is the candidate's pinned Linux/CPython 3.13 profile and its configuration-selected default pytest suite; stress-marked tests excluded by committed configuration are out of scope and must be counted. Each revision has its own committed runtime lock and exact build lock. The protocol freezes candidate frame and consecutive parent-child edge selection before outcomes are accessed.

A REUSE prediction is not itself evidence-validity. Post-decision traces and reruns may classify it VALID, INVALID, or UNVERIFIABLE, while empirical outcome agreement is recorded separately. Utility requires at least three distinct valid and empirically evaluable reuse edges, no false or invalid reuse, and positive aggregate net savings after all required pre-decision costs.

## Existing evidence and its limits

The repository contains earlier CIC Merkle CI development measurements reported as 113 commit pairs, 29,096 test executions, and 280,589 mutation results in prior discussion. Their primary artifacts, provenance, independent reproducibility, and denominators have not been verified for this manuscript. They are therefore participant-reported exploratory context, not evidence for CIR-01-C001.

The accepted protocol and its CI establish that protocol artifacts passed repository integrity checks. They do not establish that DC-001 works, is complete, or is economical.

## Current implementation status

A synthetic decision-packet prototype is under development. It is not the registered experiment implementation: it does not yet independently collect pytest selection, verify wheel archive and installed bytes, or capture process-tree runtime traces. Synthetic passing tests cannot substitute for those missing collectors or demonstrate Click behavior.

## Falsification and reporting

Report false reuse, unnecessary reruns, UNVERIFIABLE decisions, closure cost, and net savings with separate test- and edge-level denominators. A failed control, missing lock, incomplete trace, profile drift, or incomplete package mapping blocks study readiness. Any outcome-accessed sample will not be tuned or replaced.

## Limitations and next work

No confirmatory measurement has started. No candidate pair or outcome is included. The next step is a reviewed implementation and synthetic conformance package, followed by a separate readiness and owner decision before candidate access. External prior-art searches and a verified bibliography remain outstanding.


## Source-survey addendum (v0.2 · 2026-12-13)

### Existing CIC implementation and evidence boundary

The public [CIC-Relay verification manifest at commit 42c1b2b](https://github.com/CentralInfraCore/CIC_Relay/blob/42c1b2b510028ccc1e286071ff584c0ae639fa75/pkg/merkle/manifest.go) computes a fixed six-subtree Merkle root over source identity/tree digest, build environment, declared inputs, artifact, validation, and audit fields. This is committed implementation evidence for artifact/build provenance. It is not the proposed per-test dependency-closure algorithm and does not establish that test evidence can safely be reused across revisions. The associated [Merkle implementation and tests](https://github.com/CentralInfraCore/CIC_Relay/tree/42c1b2b510028ccc1e286071ff584c0ae639fa75/pkg/merkle) cover deterministic tree construction; they do not supply Click test-level closure evidence.

The earlier CIC measurements (113 commit pairs, 29,096 test executions, 280,589 mutation results) remain participant-reported exploratory figures. The primary evidence package, selection procedure, denominators, and independent replay have not been verified here. They are not pooled with the registered study.

### Initial related work (not a systematic review)

Regression-test selection predates this study. Rothermel and Harrold provide an evaluation framework for comparing selection techniques and their safety/efficiency trade-offs ([1996 paper](https://userweb.cs.txstate.edu/~rp31/papersSQ/RothermelHarroldtse96.pdf)). Ekstazi reports dependency-based lightweight test selection evaluated across 615 revisions of 32 open-source projects ([ICSE 2015 paper, DOI 10.1109/ICSE.2015.230](https://doi.org/10.1109/ICSE.2015.230)). These works establish relevant prior art; they do not validate DC-001. The present protocol's distinct emphasis is a sealed pre-child reuse prediction, separate post-decision validity evidence, and accounting for total decision cost.

Search coverage is preliminary. No novelty or superiority claim is made; a systematic search and a fuller comparison of static, dynamic, and build-system-based selection remain open.


## v0.3 — Implementation-level mechanism analysis

### What the current CIC code commits to

At the publicly reachable CIC-Relay revision `42c1b2b510028ccc1e286071ff584c0ae639fa75`, the build verification manifest is a **provenance commitment**, not the per-test predictive closure proposed by DC-001. `BuildVerificationRoot` hashes six ordered subtrees: source, build environment, inputs, artifact, validation, and audit. Each subtree hashes named leaves; the final root is then signed externally. Empty manifest fields are mapped to a null marker so that a partial build retains a stable tree shape. The artifact digest has a separate canonicalization rule for WASM custom sections. See the [pinned manifest implementation](https://github.com/CentralInfraCore/CIC_Relay/blob/42c1b2b510028ccc1e286071ff584c0ae639fa75/pkg/merkle/manifest.go).

The mechanism therefore answers: **do these declared source, environment, input, output, validation, and audit values match this committed root?** It does not answer which individual tests depend on which source members, nor whether a prior test result can safely be reused after one member changes. CC-001 can serve as a conservative content-integrity reference; neither the manifest nor the earlier CIC measurements are evidence that DC-001's predictive test-level closure is complete.

The same revision's `ProofTrace` uses a versioned, domain-separated chain. `ComputeChainHashV1` binds the source digest and workflow ID, then each ordered step's name, module, input hash, and output hash with NUL separators. Timestamps are caller-supplied; the hash function does not read a clock or generate randomness. The trace is an execution record, not a proof that the supplied source identity is authentic or that a recorded observation is true. See the [pinned ProofTrace implementation](https://github.com/CentralInfraCore/CIC_Relay/blob/42c1b2b510028ccc1e286071ff584c0ae639fa75/core/cabinet/proof_trace.go).

### Relation to the registered experiment

The distinction between the two mechanisms is structural:

| Property | CIC build manifest / ProofTrace | DC-001 study method |
| --- | --- | --- |
| Unit committed | Whole build or workflow execution | Individual test evidence |
| Decision time | After declared build inputs and outputs exist | Before child tests execute |
| Main question | Integrity and provenance of a declared execution | Whether prior evidence is valid and cheaper to reuse |
| Independent child rerun | Not implied | Required for empirical agreement |

The existing Relay code supplies a concrete systems baseline and source of provenance concepts. It does not implement the registered predictive algorithm. The prototype's known lack of an independent collection/tracing pipeline remains a validity limitation; synthetic packet conformance cannot establish that the real candidate's dependencies are complete.

### Evidence boundary

The cited files are pinned source-code observations. They establish the stated data structures and hash construction, not production coverage, adversarial resistance beyond the code's stated contract, or the correctness of historical CIC aggregate counts. The previously reported 113 commit pairs, 29,096 test executions, and 280,589 mutation results remain participant-reported and unverified. CIR-01-C001 remains proposed; no Click candidate result or confirmatory measurement is added by this version.


## v0.4 — Evidence synthesis, worked examples, and prior-art comparison

### Mechanism boundary: build provenance is not test-level reuse

The pinned CIC-Relay implementation commits to a build-wide declaration. Its six ordered subtrees bind source, build environment, declared inputs, artifact, validation, and audit data. By contrast, DC-001 asks a pre-execution question for each test edge: whether the parent evidence remains applicable to the child revision. These are different units of analysis. A valid build root can establish byte-level consistency for the fields included in that manifest; it cannot establish that an individual test's dependency closure is complete.

A concrete counterfactual illustrates the distinction. If a documentation-only file changes, a conservative whole-repository digest changes and CC-001 requests a rerun. A test-specific closure could reuse a test only if the documentation file is demonstrably outside that test's execution inputs. If documentation is consumed by a generator, fixture, packaging step, or test helper, the same change may be relevant. The example explains the algorithms; it is not an observed Click result. It shows why “the output still passed” and “reuse was justified before execution” require separate evidence.

DC-001 freezes the prediction from parent evidence and child-side pre-execution inputs before running the child suite. A later child trace is validation evidence. It may invalidate an earlier prediction, but it cannot be retroactively inserted into the prediction packet. An incomplete parent trace, unmapped wheel member, unknown dynamic input, or unpinned environment yields UNVERIFIABLE; it does not become a permissive reuse result.

### What the current CIC evidence supports

| Evidence source | What it supports | What it does not support |
| --- | --- | --- |
| Pinned CIC-Relay manifest and ProofTrace source | The declared field sets and commitment/hash construction at the cited revision | Per-test dependency completeness or safe reuse |
| Accepted DC-001 v1.2 protocol | A preregistered decision/validation separation and cost model | Correctness or utility of an implementation |
| Synthetic prototype CI | The stated synthetic fixtures and negative controls pass at the tested revision | Completeness of a real Python collector, wheel inspection, or process tracer |
| Historical 113 / 29,096 / 280,589 figures | Participant-reported exploratory context | Independently reproducible results; denominators and raw provenance remain unavailable |

The historical numbers are deliberately not pooled with the prospective Click study. A mutation execution count is not a count of distinct mutants, and neither is a count of test executions. Until primary artifacts and denominators are available, those values remain unverified.

### Relation to regression-test-selection research

Ekstazi tracks dynamic file dependencies and was evaluated over 615 revisions from 32 open-source Java projects. That work demonstrates that dependency-based selection can be evaluated at repository scale, but its language/runtime and selection objective differ from DC-001's Python evidence-validity question ([Gligoric et al., ICSE 2015](https://doi.org/10.1109/ICSE.2015.230); [paper](https://users.ece.utexas.edu/~gligoric/papers/GligoricETAL15Ekstazi.pdf)). A later empirical comparison of four Java regression-test-selection tools reports an average end-to-end time reduction of 40.49%, while also reporting lower fault-detection ability for selected tests than the full suite. This motivates measuring both cost and validity rather than using test-count reduction as a success proxy ([Shin, Ghosh & Vijayasarathy, Journal of Systems and Software 186, 2022](https://doi.org/10.1016/j.jss.2021.111174)).

The comparison is not “dynamic versus Merkle” alone. DC-001 adds an evidence-validity verdict, an explicit UNVERIFIABLE state, a sealed prediction before child execution, and the full cost of collecting and checking evidence. Its practical value depends on whether these conservative gates still permit enough VALID reuse to offset their own cost. The protocol's threshold is an eligibility rule, not evidence that the threshold will be met.

### Reporting interpretation

The primary result must report separately (a) empirical result agreement after three child executions, (b) evidence-validity verdicts, and (c) net cost after collection, build, trace processing, and closure calculation. False reuse is a validity failure even if one observed rerun happens to pass. Conversely, an empirically matching result does not convert an UNVERIFIABLE reuse into valid evidence. No confirmatory Click measurement has begun; CIR-01-C001 remains proposed.

**References:** [DC-001 v1.2 protocol and study artifacts](https://github.com/CentralInfraResearch/merkle-ci/tree/1b848a77b0d19265e0bc80fad84e755895f6d878/experiments); [CIC-Relay manifest at pinned revision](https://github.com/CentralInfraCore/CIC_Relay/blob/42c1b2b510028ccc1e286071ff584c0ae639fa75/pkg/merkle/manifest.go); [ProofTrace at pinned revision](https://github.com/CentralInfraCore/CIC_Relay/blob/42c1b2b510028ccc1e286071ff584c0ae639fa75/core/cabinet/proof_trace.go).
## Synthetic predictive-control result

The current prototype now has a bounded synthetic test in which a byte-verified static closure and an explicitly stipulated closed-world fixture receipt are passed through DC-001. CI produced a `REUSE` decision for an unchanged child, then a pre-execution `RERUN` after the imported source changed; the subsequently executed child test failed as expected. The result is recorded at the exact implementation revision and CI run in the [CIR-01 evidence record](https://github.com/CentralInfraResearch/merkle-ci/blob/cdfb653dbfdd1d927a1a639d77475a7e0bc80301/experiments/evidence/CIR-01-TRACER-ELIGIBILITY-001.md).

The control exercises decision-path behavior under a test-supplied closed-world assumption. It does not show that the real tracer establishes complete or authenticated dependencies. The real OS capture remains selected-event evidence and the bridge rejects it as `UNVERIFIABLE`; no Click candidate or confirmatory measurement was run. Several failed test attempts, including an unexpectedly passing changed-dependency run and the later bytecode-cache correction, remain in the CI record. The result is an implementation characterization, not evidence for CIR-01-C001 or a claim promotion.\n\n## v0.5 revision note\n\nAdds the bounded synthetic predictive-control result and its limits to the manuscript. The OS tracer remains incomplete for eligibility; no Click measurement, commit-pair selection, or claim promotion occurred.\n\n