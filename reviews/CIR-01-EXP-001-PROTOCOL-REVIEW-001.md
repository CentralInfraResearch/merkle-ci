# CIR-01-EXP-001 — PROTOCOL-REVIEW-001 record

**Date:** 2026-12-13 (message time unavailable)  
**Disposition:** HOLD — four protocol findings require a pre-outcome amendment.  
**Source:** review text supplied in the CIR-05-CASE-004 conversation. This file records the review as a participant-provided event; it is not an authenticated GitHub review object.  
**Candidate tests/CI outcomes:** not inspected or run by the reviewer, per the supplied review.  
**Finding status in this draft:** addressed in proposed v1.1.0; awaiting critical review and owner protocol acceptance.

| Finding | Severity | Review finding | Proposed v1.1.0 response |
| --- | --- | --- | --- |
| F001 | HIGH | Whole-repository fingerprint is a conservative reference, not a test-dependent closure; changed tracked files generally force RERUN and may make the registered utility threshold unreachable. | Preserve CC-001 as reference and add a distinct per-test dependency closure DC-001. Keep commit sample fixed; if it yields too few reuse cases, report utility not demonstrated. |
| F002 | HIGH | No operational evidence procedure establishes dependency completeness; reviewer agreement alone cannot support VALID. | Define static import resolution, process-tree runtime tracing, four input classes, machine-checkable completeness gates, targeted tracer controls, and fail-closed UNVERIFIABLE. |
| F003 | MEDIUM | INVALID=0 is insufficient when REUSE may be UNVERIFIABLE. | Only count VALID and empirically evaluable reuse across at least three distinct commit pairs for preliminary utility. Report INVALID and UNVERIFIABLE separately. |
| F004 | MEDIUM | Baseline scope overstates “all tests”; stress tests are excluded; per-revision dependency/build locks and failed-but-complete evidence are underspecified. | Define the configured default suite and report stress exclusions; use each revision's own uv.lock plus a hash-pinned build lock; allow complete exit-1 per-test failure evidence only as the same failure. |

The review reported the protocol PR integrity CI as 42/42 regression tests and 18/18 mutations, and stated that it verifies repository integrity only. Its reviewer separately stated that the raw SHA-256 was not recomputed and that outcome-blind selection timing could not be independently proven.

These findings are not marked scientifically resolved or accepted. Proposed closure is limited to adding a method capable of addressing them in the draft; the revised protocol awaits review.