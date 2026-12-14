# CIR-01 — Test Evidence Validity: Predictive Dependency Closure for Test Reuse

**Working manuscript v0.7 · 2026-12-14**  
**Claim:** CIR-01-C001 — proposed  
**Study status:** confirmatory Click measurement not started  
**Review status:** draft; not peer reviewed

## Abstract

This paper examines whether content-addressed dependency closure can determine, before a child test run, when prior test evidence remains applicable after a source revision. The accepted protocol compares full-suite reruns, a whole-repository content reference (CC-001), and predictive per-test closure (DC-001). It separates a sealed pre-execution prediction from post-decision validity evidence and from empirical outcome agreement, and includes the full cost of collecting and evaluating evidence.

A bounded synthetic CI control exercised both a positive `REUSE` and a dependency-change `RERUN` through the decision mechanism. The control used byte-verified static closure data and a test-supplied closed-world receipt; it does not establish that the real runtime tracer is complete or authenticated. No Click candidate pairs, confirmatory outcomes, or claim-level measurements are reported. CIR-01-C001 remains proposed.

## 1. Introduction

Regression-test selection aims to avoid unnecessary test execution while retaining confidence that relevant failures will be detected. A test-selection decision is only useful when its dependencies are sufficiently known and the cost of deciding is lower than the cost it avoids. A passing rerun alone cannot show that a prior result was validly reusable: that requires the reuse decision to be justified before the child test executes.

This study asks:

**Can content-addressed, per-test dependency closure conservatively determine whether prior test evidence remains applicable after a source revision, with lower total cost than a full configured test-suite rerun?**

CIR-01-C001 is a proposed claim, not an established result. Relevant failure modes include false reuse, unnecessary reruns, incomplete or unauthenticated dependency evidence, and decision overhead that exceeds avoided execution cost.

## 2. Related work

Regression-test selection has a substantial history. Rothermel and Harrold describe evaluation criteria for the safety and efficiency of test-selection techniques ([1996 paper](https://userweb.cs.txstate.edu/~rp31/papersSQ/RothermelHarroldtse96.pdf)). Ekstazi uses dynamic file dependencies and reports evaluation across 615 revisions from 32 open-source Java projects ([Gligoric et al., ICSE 2015](https://doi.org/10.1109/ICSE.2015.230); [paper](https://users.ece.utexas.edu/~gligoric/papers/GligoricETAL15Ekstazi.pdf)). A later comparison of four Java regression-test-selection tools reports reduced end-to-end time alongside lower fault-detection ability than full-suite execution, motivating joint measurement of cost and validity ([Shin, Ghosh & Vijayasarathy, 2022](https://doi.org/10.1016/j.jss.2021.111174)).

These studies establish relevant prior art but do not validate DC-001. The present design emphasizes a pre-child sealed prediction, a distinct post-decision evidence-validity assessment, an explicit `UNVERIFIABLE` outcome, and full decision cost. The literature search remains preliminary and is not a systematic review; no novelty or superiority claim is made.

## 3. Method and study design

The accepted prospective protocol CIR-01-EXP-001 v1.2.0 compares:

1. **Full rerun:** the candidate’s pinned Linux/CPython 3.13 profile and configuration-selected default pytest suite. Stress-marked tests excluded by committed configuration are out of scope and must be counted.
2. **CC-001:** a conservative whole-repository content-addressed reference.
3. **DC-001:** predictive per-test closure, with the prediction sealed before child execution and post-decision validation kept separate.

The protocol fixes the candidate frame and consecutive parent–child edge selection before outcomes are accessed. Each revision has its own committed runtime lock and exact build lock.

For each edge, the study records separately:

- the pre-execution decision (`REUSE`, `RERUN`, or `UNVERIFIABLE`);
- empirical agreement from three child-suite executions;
- evidence validity (`VALID`, `INVALID`, or `UNVERIFIABLE`);
- closure and total decision costs, including required collection, build, trace processing, and closure calculation.

A later child trace can challenge a prediction but cannot be inserted retroactively into its sealed input packet. Missing locks, incomplete traces, unmapped package contents, unknown dynamic inputs, or profile drift prevent a positive validity verdict. Utility requires at least three distinct, empirically evaluable `VALID` reuse edges, no false or invalid reuse, and positive aggregate net savings after all required pre-decision costs. This is a protocol eligibility rule, not a result.

## 4. Implementation and source basis

At the pinned CIC-Relay revision `42c1b2b510028ccc1e286071ff584c0ae639fa75`, `BuildVerificationRoot` hashes six ordered subtrees covering source, build environment, declared inputs, artifact, validation, and audit fields ([manifest implementation](https://github.com/CentralInfraCore/CIC_Relay/blob/42c1b2b510028ccc1e286071ff584c0ae639fa75/pkg/merkle/manifest.go)). The root commits to declared build-level data. It does not identify each test’s dependencies or show that a prior test result can be reused after a source change.

The same revision’s `ProofTrace` chains a source digest, workflow identifier, and ordered step fields using a versioned hash construction ([ProofTrace implementation](https://github.com/CentralInfraCore/CIC_Relay/blob/42c1b2b510028ccc1e286071ff584c0ae639fa75/core/cabinet/proof_trace.go)). It records supplied execution data; the hash construction alone does not authenticate the source identity or prove that an observation is true.

Accordingly, the existing CIC mechanisms are provenance and integrity context, not an implementation of predictive per-test closure. The Merkle manifest’s whole-build commitment is also distinct from DC-001’s pre-execution decision unit.

## 5. Results and available evidence

### 5.1 Earlier exploratory figures

Historical CIC source material has now been located in the `lab/verification` branch of `CentralInfraCore/cic-primitive-forms`, pinned here to commit [`5531111278ec6cf78a2c5446a46b1f9c1d210524`](https://github.com/CentralInfraCore/cic-primitive-forms/blob/5531111278ec6cf78a2c5446a46b1f9c1d210524/lab/RESULTS.md). The report and tracked machine outputs identify 113 parent–child commit pairs and 29,096 test executions through the repository history ending at `314475a`. The data-edge output records 24,973 potentially reusable test executions (85.8%), compared with 16,110 (55.4%) under the coarser rule that reruns on any data change. A separate mutant-history output covers 92 pairs and 183,219 Go plus 97,370 Rust mutant verdict executions, totaling 280,589 verdict executions; these are not 280,589 distinct mutants. The linked report and files are primary source artifacts for the reported counts, but this manuscript has not independently replayed them.

These are exploratory repository-history measurements on a lab branch, not CI behavior: the report states that no result was skipped or reused in CI and that analysis cost was not compared with time saved. The 85.8% figure was initially affected by a known implicit-`iota` dependency gap. The report separately gives a conservative 12,689/29,096 (43.6%) subset when exposed Go runs are withheld, and a later const-group rule that reproduced the same 24,973 eligible-run list on that history. That follow-up is not an independent sample or proof of general safety. The 113-pair figures remain separate from the prospective Click study. Mutation verdict executions, distinct mutants, test executions, and commit-pair counts are different units.

### 5.2 Bounded synthetic predictive control

A synthetic CI control passed a byte-verified static closure and an explicitly stipulated closed-world fixture receipt through DC-001. It produced `REUSE` for an unchanged child, then a pre-execution `RERUN` after an imported source changed; the subsequent child test failed as expected. The result is recorded in the [CIR-01 evidence record](https://github.com/CentralInfraResearch/merkle-ci/blob/cdfb653dbfdd1d927a1a639d77475a7e0bc80301/experiments/evidence/CIR-01-TRACER-ELIGIBILITY-001.md).

This establishes decision-path behavior under the fixture’s closed-world assumption. It does not establish complete or authenticated runtime dependency evidence, nor does it demonstrate Click behavior. The real OS tracer observes selected events but still reports incomplete coverage; the bridge therefore treats its evidence as `UNVERIFIABLE` and ineligible for prediction.

The development record retains failed attempts, including a changed-dependency child that unexpectedly passed before bytecode-cache behavior was controlled. The final control asserts the imported source path and disables Python bytecode caching. These corrections improve the validity of the synthetic characterization but do not resolve real-tracer completeness.

### 5.3 Whole-repository reference and test-specific closure

A documentation-only change illustrates the methods’ different granularity: CC-001 changes when any repository content changes, whereas DC-001 could reuse a test only if the changed file is demonstrably outside that test’s execution inputs. Documentation can still affect generated fixtures, packaging, helpers, or tests, so the example is conceptual rather than an observed Click outcome.

## 6. Discussion

The available evidence supports a narrow implementation characterization: the synthetic decision path can emit both reuse and rerun decisions under an explicit fixture assumption, while incomplete real-tracer evidence is rejected. This is useful positive evidence that the prototype is not simply an always-rejecting decision rule. It is not evidence that real dependencies are complete, that a real reuse is valid, or that the method is economical.

The distinction among outcome agreement, evidence validity, and cost remains central. A child run that happens to pass cannot retroactively justify a pre-run reuse decision. Conversely, an empirically matching result with `UNVERIFIABLE` evidence is not a valid reuse. The confirmatory study must report all three dimensions independently.

## 7. Limitations

No confirmatory measurement has started. No Click commit pair has been selected or evaluated. The synthetic receipt stipulates a closed world and therefore cannot validate the completeness or authenticity of the real tracer. Runtime collection, package-to-source mapping, and dynamic dependencies remain measurement-readiness concerns.

The recovered historical artifacts improve traceability but have not been independently replayed. Their commit-pair and execution denominators describe one repository history and do not estimate behavior across projects. The Click protocol compares full reruns, CC-001, and DC-001; it has no executed head-to-head arm for an established selective method. Ekstazi is relevant prior work, not a measured comparator, and its Java results cannot be transferred directly to the pinned Python/pytest candidate. Before any comparative or superiority claim, a suitable comparator for the candidate’s language and test profile must be selected and frozen.

The v1.2 cost rule measures direct study decision costs, but does not estimate the lifecycle economics of developing the tracer/collector or retaining and validating evidence over time. Such one-time and storage costs must be reported separately or explicitly amortized in a reviewed protocol amendment; they must not be silently treated as zero. The source survey is selective, and no systematic literature review has been completed. The evidence does not establish causal benefit, generality, or superiority over existing selection techniques.

## 8. Conclusion

The pinned CIC-Relay manifest and ProofTrace provide concrete build-provenance mechanisms, but they do not implement predictive test-level reuse. A bounded synthetic control demonstrates both `REUSE` and dependency-triggered `RERUN` in the prototype under a test-supplied closed-world assumption. Real-tracer completeness and authenticated dependency evidence remain unresolved, and the Click confirmatory measurement remains on hold.

CIR-01-C001 remains proposed. No claim promotion or confirmatory result is reported.

## References

- [CIR-01-EXP-001 v1.2.0 protocol and study artifacts](https://github.com/CentralInfraResearch/merkle-ci/tree/1b848a77b0d19265e0bc80fad84e755895f6d878/experiments).
- [CIC-Relay manifest, pinned revision](https://github.com/CentralInfraCore/CIC_Relay/blob/42c1b2b510028ccc1e286071ff584c0ae639fa75/pkg/merkle/manifest.go).
- [CIC-Relay ProofTrace, pinned revision](https://github.com/CentralInfraCore/CIC_Relay/blob/42c1b2b510028ccc1e286071ff584c0ae639fa75/core/cabinet/proof_trace.go).
- [CIR-01 synthetic evidence record](https://github.com/CentralInfraResearch/merkle-ci/blob/cdfb653dbfdd1d927a1a639d77475a7e0bc80301/experiments/evidence/CIR-01-TRACER-ELIGIBILITY-001.md).
- [Historical CIC verification-lab report, pinned source revision](https://github.com/CentralInfraCore/cic-primitive-forms/blob/5531111278ec6cf78a2c5446a46b1f9c1d210524/lab/RESULTS.md).
- [Historical test backtest output](https://github.com/CentralInfraCore/cic-primitive-forms/blob/5531111278ec6cf78a2c5446a46b1f9c1d210524/lab/results/backtest-314475ab14e0.json) and [data-edge output](https://github.com/CentralInfraCore/cic-primitive-forms/blob/5531111278ec6cf78a2c5446a46b1f9c1d210524/lab/results/backtest-data-314475ab14e0.json).
- [Historical mutation backtest output](https://github.com/CentralInfraCore/cic-primitive-forms/blob/5531111278ec6cf78a2c5446a46b1f9c1d210524/lab/results/backtest-mutants-314475ab14e0.json).
