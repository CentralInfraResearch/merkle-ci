# CIR-01-HISTORICAL-LAB-RECORD-001 — Source-retrieved exploratory outputs

**Recorded:** 2026-12-14  
**Source repository:** `CentralInfraCore/cic-primitive-forms`  
**Source branch and exact revision:** `lab/verification` at `5531111278ec6cf78a2c5446a46b1f9c1d210524`  
**Status:** source-retrieved and repository-tracked; not independently replayed; not confirmatory evidence.

## Observed outputs

The versioned [lab/RESULTS.md](https://github.com/CentralInfraCore/cic-primitive-forms/blob/5531111278ec6cf78a2c5446a46b1f9c1d210524/lab/RESULTS.md) and machine-readable outputs ([backtest](https://github.com/CentralInfraCore/cic-primitive-forms/blob/5531111278ec6cf78a2c5446a46b1f9c1d210524/lab/results/backtest-314475ab14e0.json), [data-edge backtest](https://github.com/CentralInfraCore/cic-primitive-forms/blob/5531111278ec6cf78a2c5446a46b1f9c1d210524/lab/results/backtest-data-314475ab14e0.json), [mutant history](https://github.com/CentralInfraCore/cic-primitive-forms/blob/5531111278ec6cf78a2c5446a46b1f9c1d210524/lab/results/backtest-mutants-314475ab14e0.json)) report a history ending at `314475a`:

- 113 parent–child commit pairs and 29,096 test executions.
- A coarse rule that reruns after any data change classified 16,110 executions (55.4%) as reusable.
- A data-edge rule classified 24,973 executions (85.8%) as potentially reusable. These percentages use different dependency rules and are not conflicting estimates of one identical policy.
- A separate mutant-history output covers 92 pairs and 280,589 mutant verdict executions (183,219 Go; 97,370 Rust). This count is executions/verdicts, not unique mutants.

The report also records an implicit Go `iota` dependency gap, a conservative adjusted figure of 12,689/29,096 (43.6%), and a later same-history const-group rule. It reports no CI tests skipped or reused and no measured comparison of analysis cost against saved execution time.

## Interpretation boundary

These values are traceable to repository-tracked report and machine output at the pinned revision, which is stronger provenance than an unlinked participant recollection. They remain exploratory outputs from the originating project. This review did not rerun the analysis, independently validate every input event, or establish that the historical environment is reproducible. They do not establish Click behavior, predictive validity, general security, or economic benefit.

The 55.4% and 85.8% figures correspond to distinct dependency policies (coarse any-data-change versus observed data-edge treatment); do not compare them as if they were the same rule with one inconsistent numerator.

Before any new comparative or confirmatory measurement, the protocol must be reviewed to specify an executed, appropriate regression-test-selection comparator and lifecycle cost boundary. Any amendment must preserve the accepted v1.2 protocol and predate outcomes.