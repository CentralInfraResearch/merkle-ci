# CIR-01 — Test Evidence Validity: Predictive Dependency Closure for Test Reuse

**Working manuscript v0.15 · 2026-12-14**  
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

Regression-test selection has a substantial history. Rothermel and Harrold describe evaluation criteria for safety and efficiency ([1996 paper](https://userweb.cs.txstate.edu/~rp31/papersSQ/RothermelHarroldtse96.pdf)). Ekstazi tracks dynamic file dependencies; its empirical evaluation covers 615 revisions from 32 open-source Java projects ([Gligoric, Eloussi & Marinov, ISSTA 2015](https://doi.org/10.1145/2771783.2771784)). A separate ICSE 2015 tool/demo paper describes lightweight test selection; it is not the source of the ISSTA empirical result. A later comparison of four Java RTS tools reports reduced end-to-end time alongside lower fault-detection ability than full-suite execution, motivating joint measurement of cost and validity ([Shin, Ghosh & Vijayasarathy, 2022](https://doi.org/10.1016/j.jss.2021.111174)).

These studies establish relevant prior art but do not validate DC-001. The present design emphasizes a pre-child sealed prediction, a distinct post-decision evidence-validity assessment, an explicit `UNVERIFIABLE` outcome, and full decision cost. The literature search remains preliminary and is not a systematic review; no novelty or superiority claim is made.

### Formal reuse and safety: prior work narrows the claim

The proposed distinction must be read against formal work on both build reuse and regression-test selection. *Build Systems à la Carte* decomposes build systems into dependency, scheduling, rebuilding, and persistence choices and gives an executable framework for reasoning about correctness (Mokhov, Mitchell, and Peyton Jones, 2018, §§2–4, [DOI 10.1145/3236774](https://doi.org/10.1145/3236774); [author full text](https://www.microsoft.com/en-us/research/wp-content/uploads/2018/03/build-systems.pdf)). This is a direct precedent for formalizing when previous computation may be reused, although its object is build tasks rather than test-result evidence.

Mansky and Gunter prove safety for a class-used RTS algorithm: safety means every deselected test would retain its result; their Isabelle/JinjaDCI formalization also identifies an unsafe collection-point choice in the motivating Ekstazi implementation and supplies a corrected one (2020, §§2–5, [DOI 10.1016/j.entcs.2020.08.004](https://doi.org/10.1016/j.entcs.2020.08.004); [open proceedings PDF](https://lsfa2020.ufba.br/lsfa2020-preproc.pdf)). This makes “safe test selection” itself an established claim. Self-adjusting computation likewise studies memoization and change propagation under mutation, with formal consistency results (Acar, Blume, and Donham, [DOI 10.1017/S0956796813000099](https://doi.org/10.1017/S0956796813000099); [full text](https://arxiv.org/abs/1106.0478)).

Accordingly, any CIC contribution cannot be “the first safe reuse of prior computation” or “the first dependency-based regression selection.” The remaining candidate is narrower: a test-outcome cache whose pre-execution reuse decision carries explicit, inspectable validity evidence and can abstain as UNVERIFIABLE, evaluated separately from post-decision outcome agreement and cost. The cited formalisms may already cover some or all of that semantics; a direct definition-level comparison is still required. The historical CIC results are retrospective evidence for a pinned implementation and mutation population, not an independent proof or a Click performance result.


### Gap-closure finding: dynamic build dependencies are already formally handled

A particularly close counterexample is Pluto, which models reusable builders that report dynamically required and produced files. Its rebuild algorithm interleaves dependency discovery and execution, checks dependency-graph invariants, and is proved sound and optimal relative to the prior dependency graph; the paper also reports an implementation with more than 25 builders and an Ant migration comparison (Erdweg, Lichter, & Weiel, OOPSLA 2015, §§1, 4–6, [DOI 10.1145/2814270.2814316](https://doi.org/10.1145/2814270.2814316); [author-hosted full text](https://www.mathematik.uni-marburg.de/~seba/publications/pluto-incremental-build.pdf)). This is stronger prior art than a generic build-cache analogy: it already treats dynamic dependency discovery as part of the soundness argument. Its object, however, is build outputs and builder execution, not a test verdict plus a pre-execution, test-specific evidence-validity decision. The distinction does not establish novelty by itself. A definition-level comparison must still determine whether DC-001's sealed prediction, explicit abstention, and separated post-decision outcome check add semantics beyond Pluto and formal RTS safety results. The historical data remain retrospective, and cannot establish general tracer completeness or external performance.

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

### 5.1 Historical laboratory evidence: replay and injected changes

The source is the lab/verification branch of CentralInfraCore/cic-primitive-forms, pinned at [5531111278ec6cf78a2c5446a46b1f9c1d210524](https://github.com/CentralInfraCore/cic-primitive-forms/blob/5531111278ec6cf78a2c5446a46b1f9c1d210524/lab/RESULTS.md). It is a laboratory branch, not the main CI gate. The report explicitly says no CI result was skipped or reused. The directly inspected machine outputs include the [observed kernel decisions](https://github.com/CentralInfraCore/cic-primitive-forms/blob/5531111278ec6cf78a2c5446a46b1f9c1d210524/lab/results/kernel-backtest-both-observed-314475ab14e0.json), [child-outcome comparison](https://github.com/CentralInfraCore/cic-primitive-forms/blob/5531111278ec6cf78a2c5446a46b1f9c1d210524/lab/results/shadow-check-both-314475ab14e0.json), [Go](https://github.com/CentralInfraCore/cic-primitive-forms/blob/5531111278ec6cf78a2c5446a46b1f9c1d210524/lab/results/mutant-shadow-fixed-c70bea9.json.gz) and [Rust](https://github.com/CentralInfraCore/cic-primitive-forms/blob/5531111278ec6cf78a2c5446a46b1f9c1d210524/lab/results/mutant-shadow-rust-fixed-c70bea9.json.gz) mutant outputs, and their counterfactual controls. The [evidence record](../experiments/evidence/CIR-01-HISTORICAL-LAB-RECORD-001.md) lists the output identities, category counts, exclusions, and interpretation limits. The following are repository-history analyses and controlled mutant experiments, not measured CI speed-ups.

#### Earlier structural, data, and mutant controls (report §§3–9)

Before the later kernel analyses, a coverage comparison on tree 8b0ccc1 reported zero Go/Rust test functions outside the typed closure, but mean closure precision of 0.59/0.58; median rerun shares for a changed product function were 13%/6% (Go graph/coverage) and 16%/6% (Rust graph/coverage). The older CIC navigation graph missed 248 Go tests (261 distinct functions). This is a bounded structural comparison, not a head-to-head evaluation against an established selective-testing product.

The data controls corrupted inputs and compared observed failures with traced reads: 15 of 36 corruptions caused a test failure, and no failing test lacked the changed file in its recorded reads. Omitting corpus/patch/vectors.yaml from all data records produced 37 misses. A directory-relative openat case showed why unresolved reads must be opaque and withheld. A later fixed-tracer replay over 38 parents reported the same 24,973 eligible runs, 205 changed-read runs, and no opaque reads. These controls characterize the pinned lab and do not establish completeness for unobserved inputs.

A separate 92-pair mutation-verdict backtest counted 280,589 verdict executions (183,219 Go; 97,370 Rust), not unique mutants. The strict carry rule reported 56% Go and 59% Rust; a looser kill rule was an upper bound of 82%/81%. The Rust cost-weighted figure was 53%, but the cost table covered only 43% of mutants. Samples used to estimate carried verdicts came from one commit pair; the report estimates about 73% Go and 79% Rust under that sample, not a general rate.

Planted-edge-drop, dispatch, omitted-data, unknown-test-node, and relative-open controls exposed specified gaps and were detected by their checks. The lab history reports that a review dated 2026-11-01 identified an unknown-closure acceptance and a directory-fd path-resolution omission, followed by fixes. The retained primary record does not establish the reviewer’s identity or independence; these are documented lab corrections, not independent security certification.

The iota analysis found 12,284 of 13,073 older-rule-reusable Go runs (94.0%) reached an exposed const. It found zero semantic-change candidates and zero verified historical failures; four changes also changed other closure code, so the historical sequence did not isolate an iota-induced wrong reuse. A const-group rule was qualified on three probes and rekeyed the history with the same 24,973 eligible-run list, but the synthetic old-model probes still demonstrate a gap. This is a result about this history and these probes, not proof that the construct is universally safe.

#### Rules and qualification stages

The report gives several stages over the same nominal 29,096 historical Go/Rust test-execution denominator. They use different dependency rules and evidence requirements; they are not interchangeable estimates of one fixed policy.

| Historical rule or stage | REUSE_ELIGIBLE | Interpretation |
|---|---:|---|
| Coarse rule: any data change forces rerun | 16,110 / 29,096 (55.4%) | Earlier exploratory backtest |
| Initial data-edge rule | 24,973 / 29,096 (85.8%) | Potential reuse under the then-current closure; known iota gap |
| Conservative iota exclusion | 12,689 / 29,096 (43.6%) | Exposed Go runs withheld; constructed lower bound, not observed loss |
| First qualified kernel | 18,733 / 29,096 (64.4%) | Unsupported constructs withheld |
| After alias probes | 19,361 / 29,096 (66.5%) | Three tested alias mechanisms qualified; generic probe still failed |
| After dispatch correction | 23,372 / 29,096 (80.3%) | Eleven dispatch cases informed the correction |
| Observed-outcome kernel | 23,168 / 29,096 (79.6%) | Final reported eligibility after observed verdicts and qualification |

The initial 85.8% and 55.4% came from an earlier cache. The erratum in §10.6 says its keys may have been produced by multiple processes with different PYTHONHASHSEED values; those two figures were not remeasured after deterministic key construction and could be underestimates. The iota exposure pass reproduced the same cached list, establishing internal consistency, not deterministic reproduction. The later qualified-kernel stages are distinct analyses and should not be read as a single monotonic validation curve.

The final observed-outcome machine output reports Go decisions of 12,782 REUSE_ELIGIBLE, 1,995 RERUN_REQUIRED, and 126 UNVERIFIABLE; Rust reports 10,386, 1,520, and 1,770 respectively. The shadow-check output reports 23,168 consistent reuse-eligible decisions, zero FALSE_REUSE, and 12 Rust NO_STABLE_OUTCOME cases. The denominator reconciliation is directly reproducible from the two pinned JSON files. Their 113 commit identifiers are unique and match in the same order (0 missing, duplicate, or mismatched identifiers). For every paired row, the `new` count agrees. The original backtest rows satisfy `tests = new + reusable + code + data + env + unreadable`. In the observed-kernel rows, the six flat Go/Rust category fields are present for decision-bearing rows; omitted category fields count as zero. Each row satisfies `tests = new + go_REUSE_ELIGIBLE + go_RERUN_REQUIRED + go_UNVERIFIABLE + rust_REUSE_ELIGIBLE + rust_RERUN_REQUIRED + rust_UNVERIFIABLE`. The 20 rows with zero tests have no decision fields; the remaining new-only row contributes its new-test count. There are zero row-level partition mismatches. Totals are 29,096 tests, 517 new tests, and 28,579 decisions: 23,168 REUSE_ELIGIBLE + 3,515 RERUN_REQUIRED + 1,896 UNVERIFIABLE. Thus 23,168/29,096 = 79.63% of all historical test executions were eligible, while 23,168/28,579 = 81.07% of decision-bearing cases were eligible. These answer different questions. This is a deterministic consistency check over existing outputs, not a lab replay or new experiment.

This zero-false-reuse history is weak as a falsification test: the Go history is green, and no stable parent-pass/child-fail case occurs. A model that made unsafe decisions could still produce zero false reuse on such a history. Rust also has a timing-sensitive test whose unstable outcomes are withheld as UNVERIFIABLE.

#### Injected semantic changes

To create failing outcomes, the lab mutated product code and ran parent and mutant tests. The fixed-model outputs report:

| Fixed measured assurance | Go | Rust |
|---|---:|---:|
| Mutants generated / evaluated / dropped | 329 / 316 / 13 | 106 / 106 / 0 |
| Mutants killed / survived | 268 / 48 | 94 / 12 |
| Stable failing mutant–test pairs | 2,714 | 1,454 |
| RERUN_REQUIRED among stable failures | 2,685 | 1,415 |
| UNVERIFIABLE among stable failures | 29 | 39 |
| False REUSE_ELIGIBLE among stable failures | 0 | 0 |
| Unstable pairs | 9 | 2 |
| No outcome after repeated/isolated execution | 554 pairs in four mutants | 0 |

For Go, 13 mutants were dropped for compile failure or timeout; 48 survived, and 554 test–mutant pairs in four mutants still had no outcome after the 120-second limit. The earlier run observed only 1,819 failing tests because panic/fatal termination prevented later tests from running; the corrected rounds observed 2,714 stable failures. The 48 survivors, including 12 of 18 targeted iota mutants, show lack of test sensitivity for those changes, not a safe reuse decision.

For Rust, only six mutants were inside a trait implementation, so the targeted class was small. The sample is textual and does not cover data-file or environment mutations. The report identifies 1,435 proptest runs as incomplete-analysis UNVERIFIABLE and 73 timing-test runs as nondeterministic in the earlier rule.

The old-model “everything vouched” controls are counterfactual controls, not the behavior of the measured assurance path: the Go control produced 12 false reuse decisions across three iota mutants; the Rust control produced 17 across 17 mutants. The targeted honest-assurance controls instead withheld all observed failing cases: Go had 35 UNVERIFIABLE failures (with 12 unchanged keys), and Rust had seven UNVERIFIABLE failures (with four unchanged-key cases). These are different samples and should not be treated as a paired estimate of comparative performance.

#### Deterministic-key erratum and evidentiary boundary

Section 10.6 found that cycle edges were hashed in Python set iteration order. The same graph could receive different keys across processes, causing unnecessary reruns, not false reuse. Sorting fixed the instability, and an eight-hash-seed test distinguished the fixed implementation from the old one. Re-running the kernel backtest with deterministic keys left its reported decision categories unchanged (Go 12,782 / 1,995 / 126; Rust 10,386 / 1,520 / 1,770). The older 55.4% and 85.8% cache-based backtests were not independently rebuilt.

These outputs are source-retrieved and machine-readable, but this study did not independently replay them. The mutation experiments are bounded falsification evidence for the sampled changes and pinned builds; they do not prove dependency completeness, establish behavior on Click, demonstrate CI acceleration, or generalize to other projects. The report itself says analysis cost was not set against saved execution time. Historical environment details also differ from the pinned CI toolchain (the replay used Go 1.26.9 and Rust 1.99.1; CI used Go 1.27.2).

### 5.2 Bounded synthetic predictive control

A synthetic CI control passed a byte-verified static closure and an explicitly stipulated closed-world fixture receipt through DC-001. It produced `REUSE` for an unchanged child, then a pre-execution `RERUN` after an imported source changed; the subsequent child test failed as expected. The result is recorded in the [CIR-01 evidence record](https://github.com/CentralInfraResearch/merkle-ci/blob/cdfb653dbfdd1d927a1a639d77475a7e0bc80301/experiments/evidence/CIR-01-TRACER-ELIGIBILITY-001.md).

This establishes decision-path behavior under the fixture’s closed-world assumption. It does not establish complete or authenticated runtime dependency evidence, nor does it demonstrate Click behavior. The real OS tracer observes selected events but still reports incomplete coverage; the bridge therefore treats its evidence as `UNVERIFIABLE` and ineligible for prediction.

The development record retains failed attempts, including a changed-dependency child that unexpectedly passed before bytecode-cache behavior was controlled. The final control asserts the imported source path and disables Python bytecode caching. These corrections improve the validity of the synthetic characterization but do not resolve real-tracer completeness.

### 5.3 Whole-repository reference and test-specific closure

A documentation-only change illustrates the methods’ different granularity: CC-001 changes when any repository content changes, whereas DC-001 could reuse a test only if the changed file is demonstrably outside that test’s execution inputs. Documentation can still affect generated fixtures, packaging, helpers, or tests, so the example is conceptual rather than an observed Click outcome.

## Historical evidence integration

The pinned CIC laboratory history contains a 113-pair backtest over 29,096 test-decision units. The stricter observed-kernel classification records 23,168 `REUSE_ELIGIBLE` decisions (79.63% of all units; 81.07% of the 28,579 decisions excluding 517 new tests), 3,515 `RERUN_REQUIRED`, and 1,896 `UNVERIFIABLE`. In separate Go and Rust injected-failure populations, the corrected rule recorded no false reuse among the observed stable failures; the legacy trusted control recorded 12 Go and 17 Rust false reuse cases. These populations are not fully paired. The result is a bounded historical characterization, not independent reproduction, a general safety guarantee, or measured CI speedup. The deterministic hash-formation erratum and corrected replay are retained in the source history.

The item-level provenance, scope, relation, source revision, deduplication family and limitations are recorded in [the historical evidence dossier](../artifacts/CIR-01-E001-dossier.json). The dossier is an evidence index, not a substitute for the pinned upstream records. Raw upstream SHA-256 values not available in this pass remain marked UNKNOWN.

## 6. Discussion

The available evidence supports a narrow implementation characterization: the synthetic decision path can emit both reuse and rerun decisions under an explicit fixture assumption, while incomplete real-tracer evidence is rejected. This is useful positive evidence that the prototype is not simply an always-rejecting decision rule. It is not evidence that real dependencies are complete, that a real reuse is valid, or that the method is economical.

The distinction among outcome agreement, evidence validity, and cost remains central. A child run that happens to pass cannot retroactively justify a pre-run reuse decision. Conversely, an empirically matching result with `UNVERIFIABLE` evidence is not a valid reuse. The confirmatory study must report all three dimensions independently.

## 7. Limitations

No confirmatory measurement has started. No Click commit pair has been selected or evaluated. The synthetic receipt stipulates a closed world and therefore cannot validate the completeness or authenticity of the real tracer. Runtime collection, package-to-source mapping, and dynamic dependencies remain measurement-readiness concerns.

The recovered historical artifacts improve traceability but have not been independently replayed. Their commit-pair and execution denominators describe one repository history and do not estimate behavior across projects. The Click protocol compares full reruns, CC-001, and DC-001; it has no executed head-to-head arm for an established selective method. Ekstazi is relevant prior work, not a measured comparator, and its Java results cannot be transferred directly to the pinned Python/pytest candidate. Before any comparative or superiority claim, a suitable comparator for the candidate’s language and test profile must be selected and frozen.

The v1.2 cost rule measures direct study decision costs, but does not estimate the lifecycle economics of developing the tracer/collector or retaining and validating evidence over time. Such one-time and storage costs must be reported separately or explicitly amortized in a reviewed protocol amendment; they must not be silently treated as zero. The source survey is selective, and no systematic literature review has been completed. The evidence does not establish causal benefit, generality, or superiority over existing selection techniques.

## 8. Conclusion

The historical lab outputs report 23,168 of 29,096 test executions as `REUSE_ELIGIBLE` under the final observed-outcome kernel and zero false reuse among the reported stable failing test–mutant pairs in the fixed model. These are retrospective results from one repository history and specific injected-change populations; the legacy and fixed-model control samples differ, so they do not form a paired comparative estimate. They do not establish avoided CI time, external replication, or general tracer completeness. Separately, a bounded synthetic control exercises both `REUSE` and dependency-triggered `RERUN` under a test-supplied closed-world receipt; it does not establish real-tracer completeness or authenticated dependency evidence. The manuscript therefore reports bounded historical characterization and prototype behavior, not a general safety or efficiency result. The Click confirmatory measurement remains on hold.

CIR-01-C001 remains proposed. No claim promotion or confirmatory result is reported.

## Reproducibility

The historical laboratory record is pinned to `cic-primitive-forms@5531111278ec6cf78a2c5446a46b1f9c1d210524`. The 113-pair observed-kernel JSON and the Go/Rust observed and legacy-control gzip outputs are primary artifacts from that repository revision; the accompanying `lab/RESULTS.md` states the historical commands, toolchains, exclusions, and erratum. The two JSON files have the same 113 unique commit identifiers in the same order. The `new` count matches on all 113 rows. Treating omitted zero-valued categories as zero, every row satisfies `tests = new + go_RERUN_REQUIRED + go_REUSE_ELIGIBLE + go_UNVERIFIABLE + rust_RERUN_REQUIRED + rust_REUSE_ELIGIBLE + rust_UNVERIFIABLE`; there are no missing, duplicate, or mismatched rows. Aggregate totals are 29,096 tests, 517 new tests, and 28,579 decisions: 23,168 REUSE_ELIGIBLE, 3,515 RERUN_REQUIRED, and 1,896 UNVERIFIABLE. Thus 79.63% uses the full denominator, while 81.07% uses decision-bearing cases. This row-level reconciliation is a consistency check of existing outputs, not a lab replay or new experiment.

A local byte-level SHA-256 and gzip/JSON parse check was performed on the retrieved files. Those digests identify the retrieved bytes; they are not signed source attestations. The archived runs were not re-executed here. The mutant/control populations are not paired, 554 Go pairs have no outcome after the timeout, and unstable pairs are excluded from the stable-failure comparison. Consequently these data support a bounded historical characterization, not independent replication, a claim of tests actually skipped, runtime savings, or general safety.

The local archive contains 25 machine-output files from the pinned tree. The per-file raw SHA-256 and Git blob identifiers are listed in [the archive manifest](supplementary/CIR-01-lab-results-manifest.json). The manifest is part of this draft; the binary archive remains a local working copy, not an external immutable deposit.

## Supplementary Artifacts

The byte digests below are SHA-256 over files retrieved from the pinned source commit. The gzip digests cover the compressed files; the decoded JSON was also parsed and checked. These hashes identify retrieved bytes and are not signed source attestations.

| Artifact | Pinned source / contents | Raw bytes | SHA-256 |
|---|---|---:|---|
| Historical report | `lab/RESULTS.md`, §§10–10.6 | 37,178 | `d5ab8184c0531c6019cb2127d85fe0a57dc47848695a063e2378e89e1ebd42a5` |
| Coarse backtest | `lab/results/backtest-314475ab14e0.json`; 113 pairs | 31,091 | `5c78271c1d4e9c075d5c31b5a820d6341f6356a7bcfd77e8d54b4d4dd95e36b6` |
| Observed kernel | `lab/results/kernel-backtest-both-observed-314475ab14e0.json`; 113 rows | 32,656 | `09b120e403a17fa1da75aa04b04ee1d5f9b15a48f656f993319996479430f349` |
| Observed shadow check | `lab/results/shadow-check-both-314475ab14e0.json` | 423 | `239fe68563448b37d21f6113bd27278a38ec2c68e887d92c239adfadf58a9677` |
| Go corrected-kernel mutant shadow | `lab/results/mutant-shadow-fixed-c70bea9.json.gz`; 329 mutants | 264,236 | `bac2ab17f7b0b7f374217d9b835ba93aa59156f14f468ceb435fcb5bf40a3ea6` |
| Go legacy-control mutant shadow | `lab/results/mutant-shadow-control-c70bea9.json.gz` | 262,922 | `026471d0ac04a5ca8846d61667ceaa26f8fb7705cf82a8fee9f773861d8217e1` |
| Rust corrected-kernel mutant shadow | `lab/results/mutant-shadow-rust-fixed-c70bea9.json.gz`; 106 mutants | 145,340 | `39d8a75d389dd4aab6ff47940adf52f9ac5cec54d415895bf81193797328c110` |
| Rust legacy-control mutant shadow | `lab/results/mutant-shadow-rust-control-c70bea9.json.gz` | 64,282 | `b157af95ade6d91d513ea58e3216f87b806b25c859fc61709415068e4b7292e9` |

All files are pinned to `CentralInfraCore/cic-primitive-forms@5531111278ec6cf78a2c5446a46b1f9c1d210524`. The two commit-pair JSON files were reconciled row by row (113/113, no partition mismatches). The gzip outputs were hashed in compressed form and separately decompressed for content checks.
Reproduction requires the pinned source tree, the historical Go/Rust toolchains and extractor versions recorded in the report, and the original scripts. Replaying a historical data file is not the same as rerunning the laboratory experiment. The Click experiment remains unperformed.

## References

- [CIR-01-EXP-001 v1.2.0 protocol and study artifacts](https://github.com/CentralInfraResearch/merkle-ci/tree/1b848a77b0d19265e0bc80fad84e755895f6d878/experiments).
- [CIC-Relay manifest, pinned revision](https://github.com/CentralInfraCore/CIC_Relay/blob/42c1b2b510028ccc1e286071ff584c0ae639fa75/pkg/merkle/manifest.go).
- [CIC-Relay ProofTrace, pinned revision](https://github.com/CentralInfraCore/CIC_Relay/blob/42c1b2b510028ccc1e286071ff584c0ae639fa75/core/cabinet/proof_trace.go).
- [CIR-01 synthetic evidence record](https://github.com/CentralInfraResearch/merkle-ci/blob/cdfb653dbfdd1d927a1a639d77475a7e0bc80301/experiments/evidence/CIR-01-TRACER-ELIGIBILITY-001.md).
- [Historical CIC verification-lab report, pinned source revision](https://github.com/CentralInfraCore/cic-primitive-forms/blob/5531111278ec6cf78a2c5446a46b1f9c1d210524/lab/RESULTS.md).
- [Historical test backtest output](https://github.com/CentralInfraCore/cic-primitive-forms/blob/5531111278ec6cf78a2c5446a46b1f9c1d210524/lab/results/backtest-314475ab14e0.json) and [data-edge output](https://github.com/CentralInfraCore/cic-primitive-forms/blob/5531111278ec6cf78a2c5446a46b1f9c1d210524/lab/results/backtest-data-314475ab14e0.json).
- [Historical mutation backtest output](https://github.com/CentralInfraCore/cic-primitive-forms/blob/5531111278ec6cf78a2c5446a46b1f9c1d210524/lab/results/backtest-mutants-314475ab14e0.json).

### Additional literature reviewed

- Mokhov, A., Mitchell, N., & Peyton Jones, S. (2018). Build Systems à la Carte. *Proceedings of the ACM on Programming Languages*, 2(ICFP), Article 79. https://doi.org/10.1145/3236774.
- Mansky, S., & Gunter, E. L. (2020). Safety of a Smart Classes-Used Regression Test Selection Algorithm. *Electronic Notes in Theoretical Computer Science*, 351, 51–73. https://doi.org/10.1016/j.entcs.2020.08.004.
- Acar, U. A., Blume, M., & Donham, J. (2013). A Consistent Semantics of Self-Adjusting Computation. *Journal of Functional Programming*. https://doi.org/10.1017/S0956796813000099.
- Erdweg, S., Lichter, M., & Weiel, M. (2015). A Sound and Optimal Incremental Build System with Dynamic Dependencies. *Proceedings of OOPSLA 2015*, 89–106. https://doi.org/10.1145/2814270.2814316.

