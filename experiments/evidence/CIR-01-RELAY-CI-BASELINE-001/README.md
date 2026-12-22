# CIR-01-RELAY-CI-BASELINE-001 — research fork of CIC_Relay and its CI baseline

**Status:** preparation record; no experiment has run, no protocol is changed.
**Source:** [`CentralInfraCore/CIC_Relay`](https://github.com/CentralInfraCore/CIC_Relay) `main` at
`0854798cbb4d72a4a3a91dbe937ccd8d0ac2881a` (2026-12-22T08:31:41Z, merge of PR #324).
**Experimental implementation repository:** [`CentralInfraResearch/CIC_Relay`](https://github.com/CentralInfraResearch/CIC_Relay), a GitHub fork of the source.
**Scope:** create and verify the fork, and fix a measured baseline of the source's current CI. The new CI architecture is a separate work package. Changing the source repository and integrating anything back are **HOLD**.

This record does not change the status of any CIR-01 claim. `CIR-01-C001` remains `proposed`. The baseline describes one CI system on two observed events. It is a reference point for later comparison, not a result about Merkle CI.

## 1. The fork

The values below come from `records/fork-record.json`, which the GitHub API returned on 2026-12-22.

| Property | Observed |
|---|---|
| Fork | `CentralInfraResearch/CIC_Relay`, created 2026-12-22T08:35:37Z |
| Owner | `CentralInfraResearch` (Organization) |
| Visibility | public (the same as the source) |
| `parent` / `source` | `CentralInfraCore/CIC_Relay` / `CentralInfraCore/CIC_Relay` |
| `main` | `0854798…` in both repositories; compare `identical`, ahead 0, behind 0 |
| Refs | 196 branches in each repository; both tags carry the same commits |
| History | created as a GitHub fork with all branches (`default_branch_only=false`), so the object graph is shared and not rewritten |
| Licence | `LICENSE.md`, `LICENSE.yaml` and `LICENSE.meta.yaml` unchanged at the baseline. The licence is CC BY-NC-SA 4.0. GitHub reports `NOASSERTION` for both repositories because it does not recognise that file layout. |
| Provenance | the fork relation (`parent`, `source`), the description and the homepage link point to the source and to this repository. Topics: `research`, `cir-01`, `merkle-ci`, `fork`. Issues and wiki are off. |

**Licence obligations.** CC BY-NC-SA 4.0 requires attribution, non-commercial use and the same licence for adaptations. Work in the fork therefore stays under CC BY-NC-SA 4.0 and keeps the source's licence files and attribution. Whether this repository's own licence fits material derived from the fork is an owner decision. This record copies no source code here, only GitHub API metadata and workflow definitions as API records.

### Workflows stay off

GitHub Actions is **disabled for the whole fork** (`actions/permissions.enabled = false`), and the fork has 0 workflow runs. This turns off every trigger: `schedule`, `push`, `pull_request` and `workflow_dispatch`. It is stricter than disabling the three scheduled workflows (`nightly.yml`, `mutation.yml`, `renovate.yml`) one at a time. GitHub had not yet registered the fork's workflows, so the per-workflow disable endpoint returned 404 for each of them. Re-enabling needs an approved research plan. When that happens, disable the three scheduled workflows by name first and only then enable Actions.

### What was not carried over

| Surface | Fork |
|---|---|
| Actions secrets / variables / environments | 0 / 0 / 0 |
| Dependabot / Codespaces secrets | 0 / 0 |
| Deploy keys / webhooks / rulesets / direct collaborators | 0 / 0 / 0 / 0 |
| Organization secrets and variables (`CentralInfraResearch`) | 0, observed before the fork |

The source has a single repository secret, `RENOVATE_TOKEN`, which GitHub does not copy to forks. The source has no environments or variables. At the baseline, no workflow uses Vault, OIDC (`id-token`), cloud login actions or any secret other than `RENOVATE_TOKEN`. `wp4-acceptance.yml` states this explicitly. The fork grants no IAM role and holds no release key. The release signing path (`cic-tree-manifest/v4`) signs through a local Vault transit key, which exists only on the owner's machine.

**Key material in the tree.** The source tree, and so the fork, contains private keys under `embedded/pki/` (`root_ca.key`, `intermediate_ca.key`) and in test data. These files were public before the fork existed. The directory's README and `features/feature-008/spec.md` record them as development-only keys from an offline generation scratch directory, not runtime or production keys. Since 2026-11-08, `TestEmbeddedTrustHasNoRepoKnownPrivateKey` fails if a certificate whose key is in the repository is embedded again. A token-pattern scan of the tree found only test fixtures (`hvs.CAESIJlkjhgfdsaqwertyuiop…` in `pkg/m5evidence/*_test.go`) and `…demo` OCIDs.

**Organization-wide access.** One GitHub App installation in `CentralInfraResearch`, `chatgpt-codex-connector`, has `repository_selection: all`. It therefore reaches the fork with write permission on actions, contents, issues, pull requests and workflows. This was not changed. Whether to restrict it is an owner decision.

## 2. Baseline: what was measured

Two reference events, both on the same code line, and the organization's load around them:

| Event | Head | Why |
|---|---|---|
| `pull_request` | `8428f8f0066b1514e4849dde5b18b088f493b0e8` (head of PR #324) | the last PR whose merge produced the baseline. This is the gate a change must pass. |
| `push` to `main` | `0854798cbb4d72a4a3a91dbe937ccd8d0ac2881a` | the baseline commit itself |

The workflow definitions are read at the baseline commit. The pipeline is therefore the pre-restructuring one: CIC_Relay PR #326, which merges the per-PR workflows into one, was open and unmerged at the baseline and is not part of it.

### Pipeline graph at the baseline

14 workflows. Jobs with `needs` are listed with their predecessors; every other job starts on its own.

| Workflow | Triggers | Jobs | Dependencies (`needs`) | Concurrency group |
|---|---|---|---|---|
| `verify.yml` | pull_request, push | 5: verify, coverage, python, rust, ffi | none | none |
| `manifest-check.yml` | pull_request, push | manifest | none | none |
| `docgate.yml` | pull_request, push | docgate | none | none |
| `wp4-acceptance.yml` | pull_request, push | wp4-acceptance | none | none |
| `engine-cross-repo.yml` | pull_request, push | evaluator-boundary | none | none |
| `engine-cross-repo-v2.yml` | pull_request, push | evaluator-boundary-v2 | none | none |
| `o1-cross-repo.yml` | pull_request, push | producer-to-admission | none | none |
| `mutation-pr.yml` | pull_request | plan, go (matrix), rust (matrix), completeness, baseline-guard, gate (`mutation-pr`) | go, rust ← plan; completeness ← plan, go, rust; gate ← all | yes |
| `object-evidence.yml` | pull_request, workflow_dispatch | object-evidence | none | yes |
| `gate-selftest.yml` | pull_request (path filter: gate and measurement files), workflow_dispatch | 2: go, rust | none | yes |
| `nightly.yml` | push, schedule, workflow_dispatch | 8: changed, security, plan, go, rust, completeness, mutation-full, report | plan ← changed; go, rust ← plan; completeness ← plan, go, rust; mutation-full ← all; report ← all | yes |
| `mutation.yml` | schedule, workflow_dispatch | 5 | mutation-go ← plan; go-complete ← plan, mutation-go; report ← all | yes |
| `renovate.yml` | schedule, workflow_dispatch | renovate, report | report ← renovate | none |

The required checks on `main` (`raw/rules-branches-main.json`) are `coverage`, `ffi`, `manifest`, `mutation-pr`, `python`, `rust`, `verify` and `wp4-acceptance`. The full graph, with runners, timeouts and conditions, is in `records/pipeline-graph.json`.

### Results

Definitions are in the `analyze.py` docstring. Times have one-second resolution and come from the GitHub API.

| Metric | `pull_request` (PR #324) | `push` (`main`) |
|---|---|---|
| Workflows started | 9 | 8 (`nightly` was still pending at collection) |
| Jobs that ran | 38 | 11 |
| Wall time, first run created → last job done | **2808 s (46 min 48 s)** | **258 s (4 min 18 s)** |
| Mergeable, last required check done | 2808 s | 258 s (`mutation-pr` does not run on push) |
| Runner time, sum of job run times | 10 826 s (3 h 0 min) | 931 s |
| Per-job minutes rounded up | 202 | 20 |
| Queue time per job: median / p90 / max | 600 s / 887 s / 955 s | 7 s / 14 s / 21 s |
| Jobs created while the organization ran ≥ 20 jobs | 14 of 38 | 0 of 11 |
| Highest own concurrency | 12 jobs (08:12:44Z) | 10 jobs (08:32:06Z) |
| Critical workflow | `mutation-pr` | `verify` |

**Critical path, `pull_request`:** `plan` (queue 612 s, run 167 s) → `go (shard 0/14)` (queue 887 s, run 1093 s) → `completeness` (23 / 12 s) → `mutation-pr` (7 / 4 s). That is 2805 s of the 2808 s. **1529 s (54 %) is queueing and 1276 s is execution.** The 14 Go mutation shards ran between 294 s and 1093 s (sum 8503 s), so the slowest shard took 1.8 times the mean. The 8 Rust shards took 32–141 s. Without `mutation-pr`, the longest PR workflow would be `verify` at 1038 s, of which its `rust` job queued 777 s and ran 260 s.

**Critical path, `push`:** `verify` / `rust`, queue 5 s, run 252 s. Every push workflow is a single unconnected stage, so the critical path is the longest single job.

**Per-workflow, `pull_request`** (wall s / runner s / jobs): docgate 507/66/1, engine-cross-repo 449/36/1, engine-cross-repo-v2 77/51/1, manifest-check 225/5/1, mutation-pr 2808/9471/26, o1-cross-repo 434/116/1, object-evidence 607/122/1, verify 1038/729/5, wp4-acceptance 685/230/1. The run ids are in `records/metrics.json`.

**Contention.** From 07:43:49Z to 08:36:03Z, the window spanned by the two events, the `CentralInfraCore` organization ran **20 jobs at once for 903 s**. 20 is the free plan's concurrent-job limit. Runner time of overlapping runs by workflow: `cic-primitive-forms nightly` 60 049 s, `CIC_Relay mutation-pr` 9498 s, `CIC_Relay nightly` 3602 s, `cic-primitive-forms p1-proof` 3713 s, everything else below 3000 s each. (These are whole-run figures, not clipped to the window.) The PR's queue times are therefore dominated by a different repository's nightly run, not by CIC_Relay's own graph. The push came after that load had passed.

### Limits of this baseline

- **One event of each kind.** The figures describe these two events, not a distribution. A comparison needs repeated events under recorded organization load.
- **Queue time depends on the organization.** The same graph queued about 10 minutes per job during the PR and under 21 s during the push. Any later comparison must record the concurrent load, as `raw/org-overlap.json` does here, or control it.
- **Rounded minutes are a cost proxy.** GitHub-hosted runners are free for public repositories. The per-job rounded figure shows what the same jobs would cost on metered minutes; it is not a charge that was incurred.
- **Second resolution** and GitHub's own `created_at`/`started_at`/`completed_at` are the only clocks. Runner start-up is inside `run_s`.
- **Not observed:** test-level timings, cache hit rates and the steps inside each job. The job records in `raw/jobs/` list each step with its own times, if needed later.

## 3. Reproduction

```sh
# read-only collection; needs an authenticated gh with read access to the source organization
python3 -I scripts/collect.py --repo CentralInfraCore/CIC_Relay \
  --baseline 0854798cbb4d72a4a3a91dbe937ccd8d0ac2881a \
  --pr-head 8428f8f0066b1514e4849dde5b18b088f493b0e8 \
  --push-head 0854798cbb4d72a4a3a91dbe937ccd8d0ac2881a \
  --org CentralInfraCore --out <dir>
# offline derivation from the raw records; needs PyYAML
python3 -I scripts/analyze.py --dir <dir>
```

`analyze.py` is deterministic: running it again over the same `raw/` reproduced `records/metrics.json` and `records/pipeline-graph.json` byte for byte. Running `collect.py` again later returns the same runs and jobs while GitHub retains them (90 days for public repositories by default). Org-level records can differ, because other repositories' runs in the window are included as GitHub lists them at collection time.

`raw/org-overlap.json` keeps only the names of repositories that had a run in the window; it records how many repositories were scanned (41). Both named repositories are public.

Environment: Python 3.14.4, PyYAML 6.0.3, gh 2.46.0. Collected 2026-12-22 (`raw/collection.json`).

## Files

- `raw/` — GitHub API responses as returned: workflow files at the baseline, the `main` rules, runs and jobs of both events, and overlapping org runs with their jobs.
- `records/pipeline-graph.json` — the workflow graph derived from `raw/workflows/`.
- `records/metrics.json` — every figure in this README, per event, per run and per job.
- `records/fork-record.json` — the fork's verified state.
- `scripts/collect.py`, `scripts/analyze.py` — the collector and the analysis.
- `SHA256SUMS` — SHA-256 of every file here except itself.

## Holds

- **Source repository:** no change to `CentralInfraCore/CIC_Relay` within this work package. CIC_Relay PR #326 (CI restructuring) was opened before this package and is still open. It is outside this baseline and is an owner decision under the hold.
- **Re-integration:** nothing from the fork goes back to the source.
- **Fork Actions:** off until the research plan is approved.
- **Next work package:** the experimental CI architecture in the fork. It needs its own protocol.
