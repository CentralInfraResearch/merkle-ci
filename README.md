# Test Evidence Validity

**CIR-01 — research proposal; not peer reviewed.**

## Research question
Can content-addressed dependency closure conservatively determine whether prior test evidence remains applicable?

## Scope
False reuse, unnecessary reruns, closure cost, independent baseline; reproduce on external projects.

## Prior-art search seeds (unverified bibliography)
ReMT; Ekstazi; regression test selection; Bazel

## Workflow
Read [research policy](https://github.com/CentralInfraResearch/research-core/blob/main/POLICY.md). Submit changes as PRs. Run `python3 tools/validate.py` and `python3 -m unittest discover -s tests -v`. The CI gate verifies structure and local hashes only.

## Publication
Draft only; no results are claimed yet. Release snapshots and DOI archival are planned, not configured.
