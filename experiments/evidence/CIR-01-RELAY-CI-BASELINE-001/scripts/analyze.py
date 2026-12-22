#!/usr/bin/env python3
"""Derive the CIC_Relay CI baseline metrics from the raw records of collect.py; offline and deterministic.

    analyze.py --dir DIR        reads DIR/raw, writes DIR/records/pipeline-graph.json and DIR/records/metrics.json

Definitions (all times from the GitHub API, UTC, second resolution):
  queue_s      job started_at - job created_at
  run_s        job completed_at - job started_at          (a job that never started has none)
  runner_s     sum of run_s over the jobs of an event that started
  billable_min sum over those jobs of ceil(run_s / 60)    (GitHub-hosted minutes are counted per job, rounded up)
  wall_s       last job completed_at - first run created_at, over the runs of the event
  mergeable_s  last completed_at among the jobs named like a required check of main - first run created_at
  critical path  within a run: from the job that completed last, step to the `needs` predecessor that completed last,
               until a job without needs; the event's path is the path of the run that completed last
  concurrency  number of jobs whose [started_at, completed_at) contains the instant; org-wide uses every job of
               raw/org-overlap.json, clipped to the window from the first run created to the last run updated
Requires PyYAML (the workflow files are YAML).
"""
import argparse
import base64
import datetime as dt
import json
import math
import pathlib
import re
import statistics

import yaml


def load(p):
    return json.loads(pathlib.Path(p).read_text(encoding="utf-8"))


def ts(s):
    return dt.datetime.fromisoformat(s.replace("Z", "+00:00")) if s else None


def iso(t):
    return t.strftime("%Y-%m-%dT%H:%M:%SZ")


def secs(a, b):
    return int((b - a).total_seconds())


def triggers(on):
    if isinstance(on, str):
        return {on: {}}
    if isinstance(on, list):
        return {k: {} for k in on}
    return {k: (v or {}) for k, v in on.items()}


def graph(raw):
    """The workflows at the baseline: triggers, jobs, needs, matrix, runner, timeout."""
    out = {}
    for f in sorted((raw / "workflows").glob("*.yml.json")) + sorted((raw / "workflows").glob("*.yaml.json")):
        body = load(f)
        doc = yaml.safe_load(base64.b64decode(body["content"]))
        on = doc.get("on", doc.get(True))
        jobs = {}
        for jid, j in doc.get("jobs", {}).items():
            n = j.get("needs", [])
            jobs[jid] = {
                "name": j.get("name", jid),
                "needs": [n] if isinstance(n, str) else list(n),
                "matrix": "strategy" in j and "matrix" in j["strategy"],
                "runs_on": j.get("runs-on", "(reusable: %s)" % j.get("uses")) if "uses" not in j else "(reusable: %s)" % j["uses"],
                "timeout_minutes": j.get("timeout-minutes"),
                "conditional": "if" in j,
            }
        out[body["name"]] = {"name": doc.get("name", body["name"]), "path": body["path"], "git_sha": body["sha"],
                             "triggers": {k: sorted(v) if isinstance(v, dict) else v for k, v in triggers(on).items()},
                             "trigger_detail": triggers(on), "concurrency": doc.get("concurrency"), "jobs": jobs}
    return out


def name_regex(template):
    """A job display name with ${{ }} expressions as a regex for the names the API reports."""
    parts = re.split(r"\$\{\{.*?\}\}", template)
    return re.compile("^" + ".*".join(re.escape(p) for p in parts) + "$")


def job_id_of(wf_graph, api_name):
    for jid, j in wf_graph["jobs"].items():
        if name_regex(j["name"]).match(api_name):
            return jid
    return None


def concurrency_at(intervals, t):
    return sum(1 for a, b in intervals if a <= t < b)


def max_concurrency(intervals):
    points = sorted({a for a, _ in intervals} | {b for _, b in intervals})
    best, when = 0, None
    for p in points:
        c = concurrency_at(intervals, p)
        if c > best:
            best, when = c, p
    return best, when


def quantile(xs, q):
    if not xs:
        return None
    xs = sorted(xs)
    return xs[min(len(xs) - 1, int(math.ceil(q * len(xs))) - 1)]


def event_metrics(raw, g, event, sha, required, org_intervals):
    runs = load(raw / ("runs-%s-%s.json" % (event, sha)))
    by_file = {w["path"]: k for k, w in g.items()}
    out_runs, all_jobs = [], []
    for r in sorted(runs, key=lambda r: r["name"]):
        wf = g.get(by_file.get(r["path"]))
        jobs = load(raw / "jobs" / ("%d.json" % r["id"]))
        rj = []
        for j in jobs:
            c, s, e = ts(j["created_at"]), ts(j["started_at"]), ts(j["completed_at"])
            ran = s is not None and e is not None and j["conclusion"] not in ("skipped",) and e > s
            rec = {"name": j["name"], "job_id": job_id_of(wf, j["name"]) if wf else None, "conclusion": j["conclusion"],
                   "created_at": j["created_at"], "started_at": j["started_at"], "completed_at": j["completed_at"],
                   "queue_s": secs(c, s) if ran else None, "run_s": secs(s, e) if ran else None, "ran": ran,
                   "runner_name": j.get("runner_name"), "labels": j.get("labels"), "run_attempt": j.get("run_attempt")}
            rj.append(rec)
        ran = [x for x in rj if x["ran"]]
        last = max(ran, key=lambda x: x["completed_at"]) if ran else None
        path = []
        if last and wf:
            cur = last
            while cur:
                path.append(cur)
                preds = [x for x in ran if x["job_id"] in wf["jobs"].get(cur["job_id"], {}).get("needs", [])]
                cur = max(preds, key=lambda x: x["completed_at"]) if preds else None
            path.reverse()
        out_runs.append({"workflow": r["name"], "path": r["path"], "run_id": r["id"], "run_attempt": r["run_attempt"],
                         "conclusion": r["conclusion"], "created_at": r["created_at"],
                         "completed_at": last["completed_at"] if last else r["updated_at"],
                         "wall_s": secs(ts(r["created_at"]), ts(last["completed_at"])) if last else None,
                         "runner_s": sum(x["run_s"] for x in ran), "jobs_ran": len(ran),
                         "jobs_not_run": len(rj) - len(ran),
                         "critical_path": [{"job": x["name"], "queue_s": x["queue_s"], "run_s": x["run_s"]} for x in path],
                         "jobs": rj})
        all_jobs += [dict(x, workflow=r["name"], run_created_at=r["created_at"]) for x in rj]
    ran = [x for x in all_jobs if x["ran"]]
    first = min(ts(r["created_at"]) for r in out_runs)
    last = max(ran, key=lambda x: x["completed_at"])
    req = [x for x in ran if x["name"] in required]
    req_missing = sorted(required - {x["name"] for x in req})
    own = [(ts(x["started_at"]), ts(x["completed_at"])) for x in ran]
    peak, peak_at = max_concurrency(own)
    queues = [x["queue_s"] for x in ran]
    crit_run = max((r for r in out_runs if r["jobs_ran"]), key=lambda r: r["completed_at"])
    waits_at_full = [x for x in ran if x["queue_s"] and x["queue_s"] > 0
                     and concurrency_at(org_intervals, ts(x["created_at"])) >= 20]
    return {
        "event": event, "head_sha": sha, "workflows": len(out_runs),
        "first_run_created_at": iso(first), "last_job_completed_at": last["completed_at"],
        "wall_s": secs(first, ts(last["completed_at"])),
        "mergeable_s": secs(first, ts(max(x["completed_at"] for x in req))) if req else None,
        "required_checks_seen": sorted({x["name"] for x in req}), "required_checks_missing": req_missing,
        "jobs_ran": len(ran), "jobs_not_run": len(all_jobs) - len(ran),
        "runner_s": sum(x["run_s"] for x in ran), "billable_min": sum(math.ceil(x["run_s"] / 60) for x in ran),
        "queue_s": {"median": statistics.median(queues), "p90": quantile(queues, 0.9), "max": max(queues),
                    "sum": sum(queues)},
        "jobs_created_while_org_at_20": len(waits_at_full),
        "own_peak_concurrency": peak, "own_peak_at": iso(peak_at) if peak_at else None,
        "critical_workflow": crit_run["workflow"], "critical_path": crit_run["critical_path"],
        "runs": out_runs,
    }


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--dir", required=True)
    a = ap.parse_args()
    d = pathlib.Path(a.dir)
    raw, rec = d / "raw", d / "records"
    rec.mkdir(exist_ok=True)
    col = load(raw / "collection.json")
    g = graph(raw)
    rules = load(raw / "rules-branches-main.json")
    required = {c["context"] for r in rules if r["type"] == "required_status_checks"
                for c in r["parameters"]["required_status_checks"]}
    ov = load(raw / "org-overlap.json")
    org_jobs = [(x["repository"], x["run"]["name"], j) for x in ov["overlapping"] if "run" in x for j in x["jobs"]]
    org_intervals = [(ts(j["started_at"]), ts(j["completed_at"])) for _, _, j in org_jobs
                     if j["started_at"] and j["completed_at"] and j["conclusion"] != "skipped"
                     and ts(j["completed_at"]) > ts(j["started_at"])]
    start, end = ts(ov["window_start"]), ts(ov["window_end"])
    in_window = [(max(a, start), min(b, end)) for a, b in org_intervals if b > start and a < end]
    org_peak, org_peak_at = max_concurrency(in_window)
    events = [event_metrics(raw, g, "pull_request", col["pr_head"], required, org_intervals),
              event_metrics(raw, g, "push", col["push_head"], required, org_intervals)]
    # seconds of the window during which the organization ran 20 jobs at once (the free plan's concurrent-job limit)
    full = sum(1 for k in range(secs(start, end)) if concurrency_at(org_intervals, start + dt.timedelta(seconds=k)) >= 20)
    by_repo = {}
    for repo, wf, j in org_jobs:
        if j["started_at"] and j["completed_at"] and j["conclusion"] != "skipped":
            k = "%s %s" % (repo.split("/")[1], wf)
            by_repo[k] = by_repo.get(k, 0) + max(0, secs(ts(j["started_at"]), ts(j["completed_at"])))
    (rec / "pipeline-graph.json").write_text(json.dumps({"repository": col["repository"], "baseline": col["baseline"],
                                                         "required_checks_main": sorted(required), "workflows": g},
                                                        indent=2, sort_keys=True, default=str) + "\n", encoding="utf-8")
    metrics = {"schema": "cir-01-relay-ci-baseline-metrics/v1", "repository": col["repository"], "baseline": col["baseline"],
               "collected_at_utc": col["collected_at_utc"], "required_checks_main": sorted(required), "events": events,
               "org": {"name": ov["org"], "window_start": ov["window_start"], "window_end": ov["window_end"],
                       "peak_concurrency": org_peak, "peak_at": iso(org_peak_at) if org_peak_at else None,
                       "seconds_at_20_or_more": full, "runner_s_by_repository_workflow": dict(sorted(by_repo.items()))}}
    (rec / "metrics.json").write_text(json.dumps(metrics, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    for e in events:
        print("%-12s workflows=%d wall=%ds mergeable=%ss jobs=%d runner=%ds billable=%dmin queue_med=%ss max=%ss own_peak=%d critical=%s" % (
            e["event"], e["workflows"], e["wall_s"], e["mergeable_s"], e["jobs_ran"], e["runner_s"], e["billable_min"],
            e["queue_s"]["median"], e["queue_s"]["max"], e["own_peak_concurrency"], e["critical_workflow"]))
    print("org peak=%d at %s; seconds at >=20: %d" % (org_peak, metrics["org"]["peak_at"], full))


if __name__ == "__main__":
    main()
