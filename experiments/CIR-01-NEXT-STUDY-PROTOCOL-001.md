# CIR-01 — EVIDENCE-INTEGRATION-001: next-study protocol draft

**State:** draft for review; not preregistered; no experiment authorized or executed.

## Historical evidence and claim boundary

The historical experiment supports a bounded in-repository characterization; the external Click study remains a generalization and cost question, not the first demonstration.

## Minimum future study

External prospective comparison on a frozen project/profile; preselect commit pairs before outcomes; compare full rerun, CC-001, DC-001 and one existing test-selection baseline; record validity separately from outcome agreement and include setup, collection, storage and validation costs. Do not start until protocol and eligibility criteria are accepted.

## Required record before execution

- Exact repository, source commit, workflow/run and artifact IDs; preserve raw artifacts and compute SHA-256 from downloaded bytes.
- Freeze eligibility, exclusions, unit of analysis, grouping/deduplication, outcomes and stopping/adjudication rules before seeing new outcomes.
- Separate implementation and integration checks from empirical outcomes and generalization claims.
- Record failed, skipped, timeout, unavailable and UNVERIFIABLE observations; do not silently remove them.
- Treat reruns/retries over the same source population as repeated executions, not new independent units.
- Keep the existing claim status proposed until a separate scientific review and owner decision.

## Open decisions

- Eligible reuse fraction is not runtime speedup or net savings
- Corrected and legacy injected samples are not fully paired
- Zero observed false reuse is bounded to the recorded mutation/input population
- Hash-formation erratum and corrected replay remain part of the evidence history

Sample size, candidate selection and success thresholds remain unfrozen. This draft must be reviewed and version-pinned before any confirmatory data collection.
