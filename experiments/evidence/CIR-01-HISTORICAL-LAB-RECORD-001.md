# CIR-01-HISTORICAL-LAB-RECORD-001 — Complete processing of pinned lab results

**Source revision:** CentralInfraCore/cic-primitive-forms `lab/verification`, commit `5531111278ec6cf78a2c5446a46b1f9c1d210524`
**Source report:** [lab/RESULTS.md](https://github.com/CentralInfraCore/cic-primitive-forms/blob/5531111278ec6cf78a2c5446a46b1f9c1d210524/lab/RESULTS.md)
**Review activity:** report sections 4, 9–10.6 read; selected JSON outputs parsed, including gzip-compressed Go/Rust mutant shadow outputs. No lab script, test suite, or backtest was rerun.
**Evidence status:** source-retrieved and machine-output-checked; not independent reproduction, not Click measurement, not a CI speed-up result.


## A 10. fejezet előtti kontextus (3–9. fejezet)

- A 8b0ccc1 fára végzett typed-graph/coverage összevetés 0,59 Go és 0,58 Rust átlagos lezáráspontosságot, illetve 13%/6% és 16%/6% medián újrafuttatási arányt közöl; a korábbi navigációs gráf 248 Go-tesztet hagyott ki. Ez szerkezeti összevetés, nem teljes regression-selection összehasonlító mérés.
- Az adatkontrollokban 15/36 rontás okozott teszthibát; a hibázó teszt rekordjából egy esetben sem hiányzott az érintett fájl. A corpus/patch/vectors.yaml kihagyása 37 eltérést adott. A javított tracer 38 szülőrevízión 24 973 jogosult futtatást, 205 megváltozott olvasáskészletet és nulla átlátszatlan olvasást jelentett.
- A 92-páros korábbi mutációs verdikt-visszajátszás 280 589 verdiktvégrehajtást (183 219 Go, 97 370 Rust; nem egyedi mutáns) közölt. Szigorú szabállyal 56%/59%, a lazább felső korlát 82%/81%; a Rust költségsúlyozott értéke 53%, a mutánsok 43%-ára kiterjedő költségtáblával. Az átvitelbecslések egy commitpárból származó mintákra épültek.
- A planted-edge, dispatch, omitted-data, graphless-test és openat kontrollok, valamint egy 2026-11-01-i dátumú review által jelzett két hiba szerepel a jelentésben és a javított tesztekben. A megőrzött elsődleges rekord nem igazolja a reviewer személyét vagy függetlenségét; ezek nem független biztonsági tanúsítások.
- Az iota-kitettségi elemzés 12 284/13 073 (94,0%) régi szabály szerint jogosult Go-futtatást talált kitettségben, de nulla izolált történeti szemantikai jelöltet és nulla igazolt hibát. A const-group szabály a megadott próbákon minősült, és az előzményben ugyanazt a 24 973-as listát adta; a mesterséges próbák továbbra is mutattak régi modellbeli hiányt.

## 1. Historical eligibility stages

The report uses a nominal history denominator of 29,096 Go/Rust test executions. The stages use different rules/evidence requirements and must not be collapsed into one estimate:

| Stage/rule | Eligible | Interpretation |
|---|---:|---|
| Coarse any-data-change rerun rule | 16,110 / 29,096 (55.4%) | Earlier exploratory backtest; cache-based |
| Initial data-edge rule | 24,973 / 29,096 (85.8%) | Potential eligibility with known implicit-iota gap |
| Conservative iota exclusion | 12,689 / 29,096 (43.6%) | Exposed Go executions withheld; constructed lower bound, not observed loss |
| First qualified kernel | 18,733 / 29,096 (64.4%) | Unsupported constructs withheld |
| Alias qualification | 19,361 / 29,096 (66.5%) | Three tested alias mechanisms qualified; generic probe still failed |
| Dispatch correction | 23,372 / 29,096 (80.3%) | Eleven dispatch cases informed correction |
| Observed-outcome kernel | 23,168 / 29,096 (79.6%) | Final reported eligibility after observed verdicts and qualification |

The 55.4% and 85.8% figures come from an earlier cache. Section 10.6 reports that graph-cycle edges were hashed using Python set iteration order; the same graph could receive different keys across processes. This can cause unnecessary reruns, not false reuse. A sorted-edge fix and eight-seed test corrected the key instability. The old cache-based 55.4% and 85.8% runs were not rebuilt after this correction. The iota exposure analysis reproduced the cached 24,973 list, which shows internal consistency, not deterministic reproduction.

## 2. Observed historical outcomes

Stage outputs also directly inspected: [initial kernel backtest](https://github.com/CentralInfraCore/cic-primitive-forms/blob/5531111278ec6cf78a2c5446a46b1f9c1d210524/lab/results/kernel-backtest-314475ab14e0.json), [iota exposure](https://github.com/CentralInfraCore/cic-primitive-forms/blob/5531111278ec6cf78a2c5446a46b1f9c1d210524/lab/results/iota-exposure-314475ab14e0.json), [alias qualification](https://github.com/CentralInfraCore/cic-primitive-forms/blob/5531111278ec6cf78a2c5446a46b1f9c1d210524/lab/results/kernel-backtest-alias-qualified-314475ab14e0.json), [dispatch correction](https://github.com/CentralInfraCore/cic-primitive-forms/blob/5531111278ec6cf78a2c5446a46b1f9c1d210524/lab/results/kernel-backtest-dispatch-fixed-314475ab14e0.json), [observed kernel](https://github.com/CentralInfraCore/cic-primitive-forms/blob/5531111278ec6cf78a2c5446a46b1f9c1d210524/lab/results/kernel-backtest-observed-314475ab14e0.json), [Go replay verdicts](https://github.com/CentralInfraCore/cic-primitive-forms/blob/5531111278ec6cf78a2c5446a46b1f9c1d210524/lab/results/shadow-replay-verdicts-314475ab14e0.json), [Rust replay verdicts](https://github.com/CentralInfraCore/cic-primitive-forms/blob/5531111278ec6cf78a2c5446a46b1f9c1d210524/lab/results/shadow-replay-rust-verdicts-314475ab14e0.json.gz), and [keys moved by dispatch correction](https://github.com/CentralInfraCore/cic-primitive-forms/blob/5531111278ec6cf78a2c5446a46b1f9c1d210524/lab/results/moved-by-the-dispatch-fix-314475ab14e0.json).

Machine outputs: [kernel-backtest-both-observed](https://github.com/CentralInfraCore/cic-primitive-forms/blob/5531111278ec6cf78a2c5446a46b1f9c1d210524/lab/results/kernel-backtest-both-observed-314475ab14e0.json) (Git blob `2abead85e16b418f016ba32ab937fd0e815bfa9a`) and [shadow-check-both](https://github.com/CentralInfraCore/cic-primitive-forms/blob/5531111278ec6cf78a2c5446a46b1f9c1d210524/lab/results/shadow-check-both-314475ab14e0.json) (Git blob `1f46947510dba5634f57808a5ce17dbab6edac7b`).

| Language | REUSE_ELIGIBLE | RERUN_REQUIRED | UNVERIFIABLE |
|---|---:|---:|---:|
| Go | 12,782 | 1,995 | 126 |
| Rust | 10,386 | 1,520 | 1,770 |
| Total | 23,168 | 3,515 | 1,896 |

The shadow check reports all eligible decisions as consistent, zero FALSE_REUSE, and 12 Rust NO_STABLE_OUTCOME cases. Denominator reconciliation performed against the two pinned machine outputs: [original backtest JSON](https://github.com/CentralInfraCore/cic-primitive-forms/blob/5531111278ec6cf78a2c5446a46b1f9c1d210524/lab/results/backtest-314475ab14e0.json), blob `b1eb27e970889d076cab2dcc4667ee858e4b836e); [observed-kernel JSON](https://github.com/CentralInfraCore/cic-primitive-forms/blob/5531111278ec6cf78a2c5446a46b1f9c1d210524/lab/results/kernel-backtest-both-observed-314475ab14e0.json), blob `2abead85e16b418f016ba32ab937fd0e815bfa9a`.

The observed-kernel file contains per-commit Go/Rust category fields in its `rows` array, as well as aggregate `decisions` totals. Ninety-two rows carry one or more nonzero category fields; omitted category fields are zero. Twenty rows have zero tests and no decision fields; one new-only row has no decision fields. Joining by the unique abbreviated commit identifier gives 113/113 matches in identical order. The new-test count matches for every row. Each original row satisfies `tests = new + reusable + code + data + env + unreadable`; each observed-kernel row satisfies `tests = new + go_REUSE_ELIGIBLE + go_RERUN_REQUIRED + go_UNVERIFIABLE + rust_REUSE_ELIGIBLE + rust_RERUN_REQUIRED + rust_UNVERIFIABLE`, with omitted fields treated as zero. Row-level mismatches: 0.

A minimal reproducible check (run with the two JSON files downloaded from the pinned source revision):

```python
import json

with open("backtest-314475ab14e0.json", encoding="utf-8") as f:
    backtest = json.load(f)
with open("kernel-backtest-both-observed-314475ab14e0.json", encoding="utf-8") as f:
    kernel = json.load(f)

b_rows, k_rows = backtest["rows"], kernel["rows"]
b = {row["commit"]: row for row in b_rows}
k = {row["commit"]: row for row in k_rows}
assert len(b_rows) == len(k_rows) == 113
assert len(b) == len(k) == 113
assert [row["commit"] for row in b_rows] == [row["commit"] for row in k_rows]
assert b.keys() == k.keys()

languages = ("go", "rust")
states = ("REUSE_ELIGIBLE", "RERUN_REQUIRED", "UNVERIFIABLE")
for commit, row in b.items():
    kr = k[commit]
    assert row["new"] == kr.get("new", 0)
    old = sum(row.get(key, 0) for key in ("reusable", "code", "data", "env", "unreadable"))
    decisions = sum(kr.get(f"{lang}_{state}", 0)
                    for lang in languages for state in states)
    assert row["tests"] == row["new"] + old
    assert row["tests"] == kr.get("new", 0) + decisions

assert sum(row["tests"] for row in b_rows) == 29096
assert sum(row["new"] for row in b_rows) == 517
assert sum(k[row["commit"]].get(f"{lang}_REUSE_ELIGIBLE", 0)
           for row in b_rows for lang in languages) == 23168
assert sum(k[row["commit"]].get(f"{lang}_RERUN_REQUIRED", 0)
           for row in b_rows for lang in languages) == 3515
assert sum(k[row["commit"]].get(f"{lang}_UNVERIFIABLE", 0)
           for row in b_rows for lang in languages) == 1896
```

This is a deterministic consistency check of existing outputs, not a lab replay or new experiment. The reviewer’s row-level finding is now directly reproducible from the source files; it is not merely attributed to a reviewer report.

Rates: 23,168 / 29,096 = 79.63% of all historical test-execution units; 23,168 / 28,579 = 81.07% of decision-bearing cases. The denominator includes new tests for the first rate; the second excludes them. They answer different questions.

The zero false-reuse result on ordinary history has little falsification power: the Go history is green and has no stable parent-pass/child-fail case. Rust also withholds a timing-sensitive test when its outcome is unstable. This historical replay does not validate safety by itself.

## 2.1 Qualification probes and dispatch correction

Section 10.1 qualified three tested alias mechanisms (alias retargeting, a method change behind an unchanged alias, and formatting an alias value); a negative control without conversions failed the third. The generic-function probe remained unqualified: formatting a type parameter can dispatch to a changed String method without moving the test key. The report says 87% of the then-withheld 4,700 Go runs involved generic functions, so the hypothetical 80.5% if all were qualified was not reached.

Section 10.2 used eleven Go dispatch source pairs. Nine showed a failing test with an unchanged key before correction. The fix added 225 graph edges on 117 declarations and removed none. It moved keys in 61 historical runs previously reused by the older rule. On isolated parent/child checks, 59 passed on both sides, two were inconclusive because the upstream registry checkout was absent, and zero were parent-pass/child-fail. This characterizes the tested dispatch cases; it does not establish reflection completeness or all external package methods.

The Rust characterization used eleven implicit-call probes; ten keys moved, while the Drop implementation for a parameterized type did not until the qualification rule was corrected. The report says the fix added 65 edges on nine types. These probes are targeted controls, not prevalence estimates.

### Ordinary-history replay details

The Go replay ran each suite twice at each of 114 commits. The two runs agreed; no build failed. Four TestDump helpers were skipped, so a skip did not count as a pass. The Rust replay also ran each test binary twice; 12 cases lacked stable outcomes. The shadow-check reports zero false reuse, but the green history supplies no stable failing child outcome against which to test that error class. The stable-failure evidence therefore comes from the injected-mutant analysis below, not the ordinary-history replay.

## 3. Injected semantic changes

Fixed measured-assurance outputs: [Go](https://github.com/CentralInfraCore/cic-primitive-forms/blob/5531111278ec6cf78a2c5446a46b1f9c1d210524/lab/results/mutant-shadow-fixed-c70bea9.json.gz), Git blob `3d11de059d4d75c1dfcb8c99c7797cdd18163138`; [Rust](https://github.com/CentralInfraCore/cic-primitive-forms/blob/5531111278ec6cf78a2c5446a46b1f9c1d210524/lab/results/mutant-shadow-rust-fixed-c70bea9.json.gz), Git blob `2b778068c3c20300961c8fab63fdeae49bfd126b`. The compressed JSON was read from the pinned Git object and its summary fields parsed.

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

Go: 13 mutants were dropped for compile failure or timeout; 48 survived. The first run observed only 1,819 failures because panic/fatal termination stopped later tests; repeated observation raised this to 2,714 stable failures. Four mutants left 554 pairs without an outcome after a 120-second limit. Twelve of 18 targeted iota mutants survived, indicating test insensitivity to those changes.

Rust: only six mutants were inside a trait implementation, so the targeted class was small. The sample is textual and does not cover data-file or environment mutations. The report identifies 1,435 proptest runs as incomplete-analysis UNVERIFIABLE and 73 timing-test runs as nondeterministic under the earlier rule.

## 4. Controls and first-run corrections

Counterfactual controls using the old model while asserting that everything was vouched: [Go control](https://github.com/CentralInfraCore/cic-primitive-forms/blob/5531111278ec6cf78a2c5446a46b1f9c1d210524/lab/results/mutant-shadow-control-c70bea9.json.gz), blob `71d481f5b56048ac8f6de15e13fc2fbdb724a838`; [Rust control](https://github.com/CentralInfraCore/cic-primitive-forms/blob/5531111278ec6cf78a2c5446a46b1f9c1d210524/lab/results/mutant-shadow-rust-control-c70bea9.json.gz), blob `535d473bee476a60218de2e63210d36d023064ba`. Go produced 12 false reuse decisions across three iota mutants; Rust produced 17 across 17 mutants. These are counterfactual controls, not measured-assurance behavior and not a paired comparison against identical samples.

Targeted honest-assurance controls: [Go](https://github.com/CentralInfraCore/cic-primitive-forms/blob/5531111278ec6cf78a2c5446a46b1f9c1d210524/lab/results/mutant-shadow-honest-targeted-c70bea9.json.gz), blob `18f4d38d087142b33b34e3b373b8f61bacf515b3`; [Rust](https://github.com/CentralInfraCore/cic-primitive-forms/blob/5531111278ec6cf78a2c5446a46b1f9c1d210524/lab/results/mutant-shadow-rust-honest-c70bea9.json.gz), blob `d3055c466c330dc227c0035c83f42374f5ed0523`. All observed failing cases were withheld: Go had 35 UNVERIFIABLE failures, 12 with unchanged keys; Rust had seven UNVERIFIABLE failures, four with unchanged keys. Go targeted run had 29 aimed mutants (14 killed, 15 survived); Rust had six (five killed, one survived).

Additional exclusions/caveats from §10.4–10.5: nine Go and two Rust mutant–test pairs were unstable; four Go mutants retained 554 no-outcome pairs; 48 Go and 12 Rust mutants survived. A survivor is not a decision result. Failed builds/timeouts are dropped, not judged. Parent/child builds, toolchain identities, and Rust property-test analysis are bounded to the recorded environment.

## 5. Interpretation

The injected changes provide bounded empirical falsification evidence: in these sampled stable failing pairs, the fixed measured-assurance path chose rerun or withheld the decision, while the old-model counterfactual controls produced false reuse. This is more than a green-history replay, but it does not prove completeness, general security, Click behavior, CI acceleration, or external validity.

The deterministic-hash erratum did not produce false reuse; its reported effect was unnecessary reruns. The deterministic-key rerun preserved the observed-outcome decision categories (Go 12,782 / 1,995 / 126; Rust 10,386 / 1,520 / 1,770). The report records analysis costs but does not compare them with saved execution time. Historical replay toolchains differ from pinned CI: Go 1.26.9 and Rust 1.99.1 in the replay versus Go 1.27.2 in CI.

All values remain exploratory outputs of the originating CIC lab. No tests or lab scripts were rerun for this record; no Click measurement or claim promotion is implied.