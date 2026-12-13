# CIR-01 — Test Evidence Validity: protocol and study plan

**Working manuscript v0.1 · 2026-12-13**  
**Claim:** CIR-01-C001, proposed. **Results:** none from the registered confirmatory study. **Not peer reviewed.**

## Abstract

This manuscript frames a study of whether content-addressed dependency closure can conservatively determine when prior test evidence remains applicable after a source revision. The accepted protocol compares full reruns, a whole-repository content-addressed reference (CC-001), and a predictive per-test closure method (DC-001). The protocol requires predictions to be sealed before child tests execute, followed by independent full-suite validation. The study distinguishes empirical outcome agreement from the validity of reusing prior evidence and counts all decision costs. No confirmatory Click outcomes, commit-pair selections, or measurements are reported here. The claim remains open.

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
