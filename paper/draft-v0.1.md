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
