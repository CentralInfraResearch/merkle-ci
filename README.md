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
## Licensing

This repository has mixed, path-scoped licensing. The research manuscript and eligible original research materials are CC-BY-4.0; eligible original implementation code is Apache-2.0. Third-party and unresolved-rights files are excluded. See [LICENSE.md](LICENSE.md), [LICENSING.md](LICENSING.md), and [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md).
