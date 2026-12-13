# CIR-01-EXP-001 — External evidence-validity protocol v1.2.0

**Prospective case:** CIR-05-CASE-004. **Status:** pre-outcome amendment; owner acceptance pending. **CIR-01-C001:** proposed. **Factory:** HOLD.  
**Base:** v1.1.0. Versions 1.0.0 and 1.1.0 remain unchanged. This version carries forward their provisions except where amended below.

## Change record

PROTOCOL-REVIEW-002 found that (F001) hashing the entire wheel in every test fingerprint restores global invalidation, (F002) child runtime traces cannot support a prediction made before child execution, (F005) the cited CC-001 digest was wrong, and (F006) the total decision-cost comparison was omitted. This version separates provenance from test-level content, seals decisions before child execution, corrects the digest, and defines cost and denominators. F003 and F004 remain closed as recorded in v1.1.0.

No candidate outcomes, tests, CI outcomes, commit pairs, or closure decisions have been inspected for this amendment. Measurement remains prohibited until protocol acceptance.

## 1. Fixed design carried forward

Candidate: pallets/click at 656c391b60c93f2cb052967f7e9c66a8d678900d. Candidate frame, structural selection, date window, and first 30 consecutive non-merge parent-child edges remain exactly as registered. No outcome-based replacement, extension, reordering, or eligibility change.

Baseline: the complete configuration-selected default pytest test set under the pinned Linux/CPython 3.13 profile. Click’s committed -m 'not stress' setting excludes stress-marked tests; report their IDs/count as out of scope. Each revision uses its own committed uv.lock and a separate exact hash-pinned PEP 517/build lock. No floating dependencies. Complete exit-0 or exit-1 runs may support reuse only for the same per-test terminal result; failure is never represented as pass.

Whole-repository CC-001 remains the conservative reference arm. Its exact raw-file SHA-256 is:
23cdcd177beb9a5df000342a02f7b1cf0eeb700cf68cff0f862f578643bb9a16
The different digest cited in v1.1 is superseded here; CC-001 itself is unchanged.

## 2. Package provenance versus test dependency fingerprint (F001)

Keep the complete wheel digest as provenance metadata binding the built artifact. Do not insert that whole-wheel digest into every test fingerprint by default.

For each revision, generate a deterministic exhaustive wheel-member manifest. For every installed member, record its raw-byte digest and map it to exact source/build inputs or a deterministic generated-resource producer. Bind the manifest to the full wheel digest, source revision, build lock, build command and artifact digest. Verify every member digest against installed bytes.

A test fingerprint contains only installed project modules/resources resolved into that test’s closure, plus genuinely shared inputs that affect the test or collection: configuration, plugin/entry-point inventory, relevant package metadata, dependency/build locks, profile and suite-selection manifest. A whole-wheel digest change alone does not force all tests to rerun when the member map proves unrelated installed bytes are unchanged.

If a member is unmapped, ambiguous, nondeterministic, or not completely inventoried, affected tests are UNVERIFIABLE; if the artifact cannot safely be partitioned, fail closed for all affected tests. Never infer relevance from a diff alone.

## 3. Predictive decision boundary (F002)

Before running any child test, create and seal a decision packet for each edge. Permitted inputs are: integrity-checked prior parent per-test evidence and parent runtime trace; child source/tree and collected test-ID manifest; child static import/fixture/config analysis; child-specific locks, build lock and wheel-member provenance map created without candidate test execution; and frozen resolver, collector and profile controls.

The primary algorithm emits REUSE, RERUN, or UNVERIFIABLE per child test ID before child tests execute. Record packet digest and decision order. Child runtime traces, child results and child CI outcomes cannot be inputs to or alter this prediction.

After sealing, execute the child’s full configured suite three times in fresh isolated copies and collect a separate validation packet with child runtime traces. It evaluates the sealed prediction only. A child trace may expose a missed dependency and downgrade validity to INVALID or UNVERIFIABLE; it must never rewrite the prediction or make it retroactively predictive.

VALID predictive REUSE requires pre-decision machine-checkable completeness using parent traces, static child analysis, exact child artifact-member mapping, locks and frozen controls. A dependency that can only be discovered by running the child is not known in advance; mark the prediction UNVERIFIABLE. If post-decision child trace finds an input absent from the sealed closure, the reuse is INVALID. Reviewer agreement cannot promote an incomplete packet. Apply the same sealed-before-child boundary to CC-001.

## 4. Cost and utility (F006)

Primary cost unit is wall-clock seconds on the frozen host/profile; also report CPU seconds, peak memory and bytes read when available. For each child revision, C_full(pair) is the median of its three full-suite baseline runs; publish all raw repetitions and test counts.

For each arm and edge, C_decision includes all work required before the sealed decision: attributable setup and checkout, verification, collection, static resolution, lock/build-lock resolution and validation, child build and wheel-member mapping, required parent evidence/trace production and collection, trace parsing, closure construction/fingerprinting and decision serialization/integrity checks. Attribute the cost of creating parent trace/evidence to the edge that first produces it and include it once in the aggregate full-cost total, even if later edges reuse that stored evidence. If trace capture is embedded in a baseline test run, measure the incremental trace-capture overhead separately; do not charge the same baseline test execution twice. Measure shared setup separately and allocate it equally over the preregistered edges; show full allocated and marginal totals. No required cost category may be omitted or silently counted as zero.

C_validation is the post-decision child rerun and trace cost, reported separately and excluded from predictive decision cost. For each edge, gross avoided execution cost is the sum of child per-test full-run costs for predicted REUSE tests. Net estimated saving equals gross avoided cost minus C_decision. Report raw edge values, sum of decision costs, avoided costs and net savings, and ratio sum(C_decision)/sum(C_full). Report overhead per edge and per predicted REUSE test. Report CC-001 and DC-001 independently.

Preliminary utility requires all of: (1) at least three distinct edges each with a post-validation VALID, empirically evaluable REUSE whose stable outcome matches; (2) zero empirical false reuse and zero INVALID reuse; and (3) positive aggregate DC-001 net estimated saving after all required decision costs. UNVERIFIABLE reuse does not count. Otherwise report utility not demonstrated for this sample/profile; do not tune or replace the sample.

## 5. Denominators, aggregation, and stops

Report per arm, separately at test and edge levels:
- decision denominator: all child IDs eligible for comparison (matching plus child-only); parent-only retired IDs counted separately;
- reuse-validity denominator: every REUSE split VALID, INVALID and UNVERIFIABLE;
- empirical denominator: REUSE with stable parent and child outcomes; missing or unstable outcomes are UNVERIFIABLE;
- false-reuse rate: empirical false reuse divided by empirically evaluable REUSE;
- unnecessary-rerun rate: unchanged stable outcomes for matching-test RERUN divided by empirically evaluable matching-test RERUN;
- pair-level utility denominator: all preregistered edges, including no-reuse and uninterpretable edges.

Never pool test counts and edge counts. Show excluded denominators and reasons. Carry forward v1.1 feasibility limits: fewer than 20 interpretable edges, over 20% UNVERIFIABLE edges, or over 20% UNVERIFIABLE reuse decisions means feasibility-limited and bars an effectiveness conclusion.

Stop/HOLD on failed controls, incomplete artifact mapping, missing locks, incomplete traces, profile drift or missing evidence. Before outcomes, any further change requires a new version, rationale, bias analysis, review and owner acceptance. After outcome access, no tuning; necessary changes require a new protocol and separate sample. This amendment does not start measurement. C001 remains proposed; Factory HOLD.
