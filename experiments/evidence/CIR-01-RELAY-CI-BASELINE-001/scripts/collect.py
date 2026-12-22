#!/usr/bin/env python3
"""Collect the raw GitHub records of the CIC_Relay CI baseline (CIR-01-RELAY-CI-BASELINE-001); read-only.

    collect.py --repo OWNER/REPO --baseline SHA --pr-head SHA --push-head SHA --org ORG --out DIR

Every record is written as the API returned it (one JSON document per call, pages merged into one list), under DIR/raw.
Nothing is computed here; analyze.py derives every number from these files. Calls go through `gh api` with the caller's
authentication; no token is written anywhere.
"""
import argparse
import datetime as dt
import json
import pathlib
import subprocess
import sys

PER_PAGE = 100
MAX_PAGES = 50


def gh(path):
    """One `gh api` call; raises with gh's stderr on failure."""
    r = subprocess.run(["gh", "api", path], capture_output=True, text=True, check=False)
    if r.returncode != 0:
        raise RuntimeError("gh api %s: exit %d: %s" % (path, r.returncode, r.stderr.strip()))
    return json.loads(r.stdout)


def pages(path, key):
    """Every item of a paged listing whose items sit under `key`."""
    sep = "&" if "?" in path else "?"
    items = []
    for page in range(1, MAX_PAGES + 1):
        data = gh("%s%sper_page=%d&page=%d" % (path, sep, PER_PAGE, page))
        batch = data[key]
        items.extend(batch)
        if len(batch) < PER_PAGE or len(items) >= data.get("total_count", 0):
            return items
    raise RuntimeError("%s: more than %d pages" % (path, MAX_PAGES))


def write(out, name, obj):
    p = out / name
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps(obj, indent=2, sort_keys=True, ensure_ascii=False) + "\n", encoding="utf-8")


def runs_of(repo, sha, event):
    return [r for r in pages("repos/%s/actions/runs?head_sha=%s" % (repo, sha), "workflow_runs") if r["event"] == event]


def ts(s):
    return dt.datetime.fromisoformat(s.replace("Z", "+00:00"))


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    for a in ("--repo", "--baseline", "--pr-head", "--push-head", "--org", "--out"):
        ap.add_argument(a, required=True)
    a = ap.parse_args()
    out = pathlib.Path(a.out) / "raw"
    collected_at = dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")

    # 1. the workflow definitions at the baseline commit (the pipeline graph is read from these bytes)
    listing = gh("repos/%s/contents/.github/workflows?ref=%s" % (a.repo, a.baseline))
    write(out, "workflows/listing.json", listing)
    for f in listing:
        if f["name"].endswith((".yml", ".yaml")):
            body = gh("repos/%s/contents/%s?ref=%s" % (a.repo, f["path"], a.baseline))
            write(out, "workflows/%s.json" % f["name"], body)

    # 2. what main requires to merge
    write(out, "rules-branches-main.json", gh("repos/%s/rules/branches/main" % a.repo))

    # 3. the two reference events: every run and every job (all pages, all attempts as listed)
    window = []
    for event, sha in (("pull_request", a.pr_head), ("push", a.push_head)):
        runs = runs_of(a.repo, sha, event)
        write(out, "runs-%s-%s.json" % (event, sha), runs)
        for r in runs:
            jobs = pages("repos/%s/actions/runs/%d/jobs?filter=all" % (a.repo, r["id"]), "jobs")
            write(out, "jobs/%d.json" % r["id"], jobs)
            window += [ts(r["created_at"]), ts(r["updated_at"])]

    # 4. contention: every run of the organization that overlapped the two events, with its jobs
    start, end = min(window), max(window)
    since = (start - dt.timedelta(hours=6)).strftime("%Y-%m-%dT%H:%M:%SZ")
    repos = []
    for page in range(1, MAX_PAGES + 1):
        batch = gh("orgs/%s/repos?type=all&per_page=%d&page=%d" % (a.org, PER_PAGE, page))
        repos += [x["full_name"] for x in batch]
        if len(batch) < PER_PAGE:
            break
    overlap = []
    for full in sorted(repos):
        try:
            runs = pages("repos/%s/actions/runs?created=%%3E%%3D%s" % (full, since), "workflow_runs")
        except RuntimeError as e:
            overlap.append({"repository": full, "error": str(e)})
            continue
        for r in runs:
            if ts(r["created_at"]) <= end and ts(r["updated_at"]) >= start:
                jobs = pages("repos/%s/actions/runs/%d/jobs?filter=all" % (full, r["id"]), "jobs")
                overlap.append({"repository": full, "run": r, "jobs": jobs})
    write(out, "org-overlap.json", {"org": a.org, "window_start": start.isoformat(), "window_end": end.isoformat(),
                                     "runs_created_since": since, "repositories_scanned": len(repos),
                                     # names only of repositories with an overlapping run: the rest may be private
                                     "repositories_with_overlap": sorted({x["repository"] for x in overlap}),
                                     "overlapping": overlap})

    write(out, "collection.json", {"collected_at_utc": collected_at, "repository": a.repo, "baseline": a.baseline,
                                    "pr_head": a.pr_head, "push_head": a.push_head, "org": a.org,
                                    "gh_version": subprocess.run(["gh", "--version"], capture_output=True, text=True).stdout.splitlines()[0]})
    print("collected into %s" % out, file=sys.stderr)


if __name__ == "__main__":
    main()
