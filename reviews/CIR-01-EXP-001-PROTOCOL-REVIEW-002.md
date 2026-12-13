# CIR-01-EXP-001 — PROTOCOL-REVIEW-002 record

**Date:** 2026-12-13; source message timestamp unavailable.  
**Disposition supplied:** HOLD.  
**Source:** review text relayed in conversation; participant-provided, not an authenticated GitHub review object.  
**Finding state:** proposed responses recorded; not independently accepted or closed.

| Finding | Supplied status | Finding | Proposed response |
|---|---|---|---|
| F001 | PARTIAL | Whole-wheel digest in every test fingerprint can restore global invalidation. | Preserve full wheel digest as provenance; bind exhaustive wheel-member digests to source/build; fingerprint only relevant member bytes/shared inputs. Unmapped members fail closed. |
| F002 | PARTIAL | Child runtime trace arises only after child execution and cannot support predictive REUSE. | Seal pre-child decision packet from parent evidence/trace and child static inputs; child runtime trace is separate post-decision validation. A missed dependency can invalidate/unverify, never rewrite prediction. |
| F003 | CLOSED | Valid and empirically evaluable reuse threshold. | Carried forward from v1.1. |
| F004 | CLOSED | Baseline scope, stress exclusions, locks and completed failed-run semantics. | Carried forward from v1.1. |
| F005 | OPEN | CC-001 raw SHA citation mismatch. | v1.2 cites 23cdcd177beb9a5df000342a02f7b1cf0eeb700cf68cff0f862f578643bb9a16; CC-001 file remains unchanged. |
| F006 | OPEN | Missing complete decision-cost comparison and unclear denominators. | v1.2 defines pre-decision costs, separates post-decision validation cost, requires positive aggregate net saving for preliminary utility, and specifies test/edge denominators. |

The supplied review reports 42/42 protocol-PR regressions, 18/18 mutations, exact-head CI and a digest discrepancy. It states no external tests or repository changes were made by the reviewer. These are review-reported facts; this response did not rerun candidate tests or independently recalculate the digest.

No protocol acceptance, candidate tests, pair selection, measurements, claim promotion or Factory adoption is recorded.
