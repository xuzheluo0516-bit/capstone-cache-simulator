#!/usr/bin/env python3
"""B3/B4: audit raw formal events without importing simulator metrics or D aggregators."""
import argparse
import csv
import hashlib
import json
import math
import statistics
from collections import Counter, defaultdict
from pathlib import Path

SEEDS = tuple(range(20261111, 20261116))
POLICIES = ("FIFO", "LRU", "LFU", "GDSF", "CUSTOM")
CAPS = (32, 128, 256, 512, 1024)
WORKLOADS = ("repeated", "sequential", "mixed")
GRID = {(w, c, p) for w in WORKLOADS for c in CAPS for p in POLICIES}
SIX = {(w, 512, p) for w in WORKLOADS for p in ("CUSTOM", "LRU")}
MIXED = {(w, c, p) for w, c, p in GRID if w == "mixed"}

def require(condition, message):
    if not condition:
        raise ValueError(message)

def read(path):
    with path.open(newline="", encoding="utf-8-sig") as handle:
        return list(csv.DictReader(handle))

def key(row):
    return tuple(row[field] for field in ("scheme", "host", "path"))

def cell(row):
    return row["workload"], int(float(row["capacity_KiB"])), row["policy"]

def run_cell(row):
    return row["workload"], int(row["capacity_bytes"]) // 1024, row["policy"]

def indexed(rows, key_func):
    result = {}
    for row in rows:
        k = key_func(row)
        require(k not in result, f"duplicate row: {k}")
        result[k] = row
    return result

def check(actual, expected, label):
    a, b = float(actual), float(expected)
    if math.isnan(a) and math.isnan(b):
        return
    require(math.isclose(a, b, rel_tol=1e-9, abs_tol=1e-8),
            f"{label}: recomputed={a}, published={b}")

def excel_label(index):
    label = ""
    n = index + 1
    while n:
        n, r = divmod(n - 1, 26)
        label = chr(65 + r) + label
    return label

def audit_run(base, run, hit_latency):
    paths = {name: base / run[name + "_file"] for name in ("resources", "requests", "events")}
    for name in ("resources", "requests"):
        require(hashlib.sha256(paths[name].read_bytes()).hexdigest() == run[name + "_sha256"],
                f"input hash mismatch: {paths[name]}")
    resources = indexed(read(paths["resources"]), key)
    requests, events = read(paths["requests"]), read(paths["events"])
    require(len(requests) == len(events) == 1440, "unexpected formal request count")
    labels = {}
    clients = defaultdict(lambda: [0, 0, 0.0])
    hits = hit_bytes = total_bytes = origin = 0
    elapsed = 0.0
    capacity = int(run["capacity_bytes"])
    for step, (r, e) in enumerate(zip(requests, events), 1):
        k = key(r)
        if k not in labels:
            labels[k] = excel_label(len(labels))
        require(int(e["step"]) == step and e["client_id"] == r["client_id"]
                and e["resource_id"] == labels[k], f"event/request mismatch at {step}")
        resource = resources[k]
        size = int(resource["size_bytes"])
        require(e["result"] in ("HIT", "MISS"), "invalid result")
        hit = int(e["result"] == "HIT")
        require(not hit or size <= capacity, "oversized hit")
        t = float(e["response_ms"])
        check(t, hit_latency if hit else resource["origin_latency_ms"], "response_ms")
        hits += hit
        total_bytes += size
        hit_bytes += size * hit
        origin += size * (1 - hit)
        elapsed += t
        require(int(e["cumulative_hits"]) == hits, "cumulative hits")
        require(int(e["cumulative_origin_bytes"]) == origin, "cumulative origin bytes")
        require(0 <= float(e["cache_used_KiB"]) <= capacity / 1024, "capacity violation")
        c = clients[r["client_id"]]
        c[0] += 1
        c[1] += hit
        c[2] += t
    require(hit_bytes + origin == total_bytes, "byte invariant")
    require(sum(v[0] for v in clients.values()) == len(requests), "client request invariant")
    require(sum(v[1] for v in clients.values()) == hits, "client hits invariant")
    metrics = dict(average_response_ms=elapsed / len(requests), request_hit_rate=hits / len(requests),
                   byte_hit_rate=hit_bytes / total_bytes, origin_bytes=origin)
    return metrics, {name: (v[1] / v[0], v[2] / v[0]) for name, v in clients.items()}

def audit(generated, official):
    main = indexed(read(official / "main_table.csv"), cell)
    fair = indexed(read(official / "fairness.csv"), cell)
    pc = indexed(read(official / "per_client.csv"), lambda r: (*cell(r), r["client_id"]))
    require(set(main) == GRID, "official main grid mismatch")
    require(set(fair) == MIXED, "official fairness grid mismatch")
    results, client, fairness = defaultdict(list), defaultdict(list), defaultdict(list)
    for seed in SEEDS:
        base = generated / f"seed_{seed}"
        m = json.loads((base / "manifest.json").read_text())
        original = json.loads((official / f"seed_{seed}" / "manifest.json").read_text())
        for manifest in (m, original):
            require(manifest["seed"] == seed, "seed mismatch")
            require(manifest["planned_runs"] == manifest["completed_runs"] == 75, "run count")
            require(manifest["policy_parameters"]["CUSTOM"]["half_life"] == 20, "half-life mismatch")
            check(manifest["hit_latency_ms"], 5, "hit latency")
        originals = indexed(original["runs"], run_cell)
        runs = indexed(m["runs"], run_cell)
        require(set(runs) == set(originals) == GRID, "formal run grid mismatch")
        for k, r in runs.items():
            require(r["status"] == originals[k]["status"] == "complete", "incomplete run")
            require(r["scale"] == originals[k]["scale"] == "large", "scale mismatch")
            for field in ("requests_sha256", "resources_sha256"):
                require(r[field] == originals[k][field], f"formal input mismatch: {seed}, {k}, {field}")
            if k not in SIX | MIXED:
                continue
            metrics, clients = audit_run(base, r, float(m["hit_latency_ms"]))
            results[k].append(metrics)
            if k in SIX:
                print(f"RAW {seed} {k}: {metrics}")
            if k in MIXED:
                rates = [v[0] for v in clients.values()]
                squares = sum(v*v for v in rates)
                j = sum(rates)**2 / (len(rates)*squares) if squares else math.nan
                worst = max(clients, key=lambda name: (clients[name][1], name))
                fairness[k].append((j, clients[worst][1], worst))
                for name, v in clients.items():
                    client[(*k, name)].append(v)
    for k, runs in sorted(results.items()):
        expected = main[k]
        require(len(runs) == int(expected["n_seeds"]) == 5, "seed count")
        for metric in runs[0]:
            vals = [r[metric] for r in runs]
            check(statistics.mean(vals), expected[metric+"_mean"], f"{k} {metric} mean")
            check(statistics.stdev(vals), expected[metric+"_std"], f"{k} {metric} std")
        if k in SIX:
            print("PASS six-cell metrics:", k)
    require(set(results) == SIX | MIXED, "audited grid mismatch")
    require(set(fairness) == set(fair), "fairness grid mismatch")
    for k, items in sorted(fairness.items()):
        exp = fair[k]
        require(len(items) == int(exp["n_seeds"]) == 5, "fairness seed count")
        js = [j for j, _, _ in items if not math.isnan(j)]
        ids = Counter(i for _, _, i in items)
        for field, value in (("jain_mean", statistics.mean(js) if js else math.nan),
                             ("jain_std", statistics.stdev(js) if len(js) > 1 else (0.0 if js else math.nan)),
                             ("worst_client_ms_mean", statistics.mean(t for _, t, _ in items))):
            check(value, exp[field], f"{k} {field}")
        require(min(ids, key=lambda i: (-ids[i], i)) == exp["worst_client_id"], "worst client mismatch")
    require(set(client) == set(pc), "per-client grid mismatch")
    for k, items in client.items():
        exp = pc[k]
        require(len(items) == int(exp["n_seeds"]) == 5, "client seed count")
        h = statistics.mean(v[0] for v in items)
        t = statistics.mean(v[1] for v in items)
        baseline = statistics.mean(v[1] for v in client[(k[0], k[1], "LRU", k[3])])
        for field, value in (("hit_rate_mean", h), ("avg_response_ms_mean", t), ("delta_vs_baseline_ms", t-baseline)):
            check(value, exp[field], f"{k} {field}")
    print(f"PASS: {len(results)} metric cells; {len(fairness)} fairness cells; {len(client)} per-client rows.")

# Course audit: deliberately independent of cache_simulator and d_experiments.
import io
import os
import subprocess
import sys
from datetime import datetime
from decimal import Decimal
from fractions import Fraction

ROOT = Path(__file__).resolve().parents[1]
COURSE_FIELDS = ("requests", "hits", "misses", "request_hit_rate", "byte_hit_rate",
                 "average_response_ms", "origin_bytes", "evictions",
                 "oversized_requests", "avg_cache_utilization")
INT_FIELDS = {"requests", "hits", "misses", "origin_bytes", "evictions", "oversized_requests"}
ABS_TOL = 1e-12
REL_TOL = 1e-12
EVENT_FIELDS = ("step", "resource_id", "client_id", "result", "evicted",
                "cache_contents_oldest_first", "cache_used_KiB", "response_ms",
                "cumulative_origin_bytes", "cumulative_hits")

def csv_write(path, fields, rows):
    with path.open("w", newline="", encoding="utf-8") as h:
        writer = csv.DictWriter(h, fieldnames=fields, lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)

def cli(resources, requests, capacity, policy, dest, summary=False):
    args = [sys.executable, "-m", "cache_simulator", "--resources", str(resources),
            "--requests", str(requests), "--capacity", str(capacity),
            "--hit-latency", "5", "--policy", policy]
    if summary:
        args.extend(["--mode", "summary", "--format", "json"])
    env = dict(os.environ)
    env["PYTHONPATH"] = str(ROOT / "src") + os.pathsep + env.get("PYTHONPATH", "")
    print("CLI:", subprocess.list2cmdline(args), flush=True)
    result = subprocess.run(args, cwd=ROOT, env=env, capture_output=True, check=False)
    dest.write_bytes(result.stdout)
    dest.with_suffix(dest.suffix + ".stderr").write_bytes(result.stderr)
    require(result.returncode == 0, f"CLI exit {result.returncode}: {result.stderr!r}")
    return result.stdout.decode("utf-8")

def parse_events(path):
    with path.open(newline="", encoding="utf-8") as h:
        reader = csv.DictReader(h)
        require(tuple(reader.fieldnames or ()) == EVENT_FIELDS, "event header mismatch")
        return list(reader)

def labels_in(s):
    return [] if s == "-" else s.split(",")

def replay(resources_path, requests_path, events_path, capacity):
    resources = indexed(read(resources_path), key)
    requests = sorted(read(requests_path), key=lambda r: datetime.fromisoformat(r["timestamp"].replace("Z", "+00:00")))
    events = parse_events(events_path)
    require(len(events) == len(requests) and len(events) > 0, "event count")
    names, sizes, resident = {}, {}, []
    hits = misses = origin = requested = hit_bytes = evictions = oversized = used_sum = 0
    elapsed = Decimal(0)
    for step, (r, e) in enumerate(zip(requests, events), 1):
        k = key(r)
        if k not in names:
            names[k] = excel_label(len(names))
        label = names[k]
        res = resources[k]
        size = int(res["size_bytes"])
        sizes[label] = size
        require((int(e["step"]), e["resource_id"], e["client_id"]) ==
                (step, label, r["client_id"]), f"request mapping at {step}")
        hit = e["result"] == "HIT"
        require(e["result"] in ("HIT", "MISS"), f"invalid result at {step}")
        require(hit == (label in resident), f"residency/hit mismatch at {step}")
        victims = labels_in(e["evicted"])
        big = size > capacity
        if hit or big:
            require(not victims, f"unexpected eviction at {step}")
        else:
            for victim in victims:
                require(victim in resident, f"invalid victim at {step}")
                require(sum(sizes[x] for x in resident) + size > capacity, f"unneeded eviction at {step}")
                resident.remove(victim)
            resident.append(label)
        used = sum(sizes[x] for x in resident)
        require(used <= capacity, f"capacity at {step}")
        require(resident == labels_in(e["cache_contents_oldest_first"]), f"cache contents at {step}")
        require(Decimal(e["cache_used_KiB"]) * 1024 == used, f"cache bytes at {step}")
        response = Decimal(e["response_ms"])
        require(response == (Decimal(5) if hit else Decimal(res["origin_latency_ms"])), f"latency at {step}")
        hits += int(hit)
        misses += int(not hit)
        requested += size
        hit_bytes += size if hit else 0
        origin += 0 if hit else size
        evictions += len(victims)
        oversized += int(big)
        elapsed += response
        used_sum += used
        require(int(e["cumulative_hits"]) == hits, f"cumulative hits at {step}")
        require(int(e["cumulative_origin_bytes"]) == origin, f"cumulative bytes at {step}")
    n = len(events)
    require(hits + misses == n and hit_bytes + origin == requested, "global invariant")
    return dict(requests=n, hits=hits, misses=misses, request_hit_rate=hits/n,
                byte_hit_rate=hit_bytes/requested, average_response_ms=float(elapsed/n),
                origin_bytes=origin, evictions=evictions, oversized_requests=oversized,
                avg_cache_utilization=used_sum/(n*capacity))

def compare_value(field, actual, expected):
    if field in INT_FIELDS:
        return Decimal(str(actual)) == Decimal(str(expected))
    return math.isclose(float(actual), float(expected), abs_tol=ABS_TOL, rel_tol=REL_TOL)

def compare_metrics(actual, expected, identity, rows):
    ok = True
    for field in COURSE_FIELDS:
        a, b = actual[field], expected[field]
        passed = compare_value(field, a, b)
        rows.append(dict(case=identity, field=field, actual=a, expected=b,
                         difference=str(Decimal(str(a))-Decimal(str(b))), status="PASS" if passed else "FAIL"))
        ok &= passed
    return ok

def course_audit(out):
    out.mkdir(parents=True, exist_ok=True)
    inputs = ROOT / "data/reference"
    official = ROOT / "data/results/course/course_runs.csv"
    expected = indexed([r for r in read(official) if Decimal(r["capacity_KiB"]) == 5120],
                       lambda r: (r["workload"], r["policy"]))
    grid = {(w,p) for w in ("sequential","repetitive","mixed") for p in POLICIES}
    require(set(expected) == grid, "official course grid mismatch")
    comparisons, totals = [], []
    for w,p in sorted(grid):
        name = f"{w}_{p}"
        resources, requests = inputs/"resources.csv", inputs/f"requests_{w}.csv"
        events = out/f"{name}.csv"
        cli(resources, requests, 5242880, p, events)
        actual = replay(resources, requests, events, 5242880)
        require(actual["requests"] == 3000, f"{name}: expected 3000 requests")
        ok = compare_metrics(actual, expected[(w,p)], name, comparisons)
        totals.append(dict(case=name, **actual, status="PASS" if ok else "FAIL"))
    csv_write(out/"course_comparisons.csv", ("case","field","actual","expected","difference","status"), comparisons)
    csv_write(out/"course_totals.csv", ("case",*COURSE_FIELDS,"status"), totals)
    print("B_COURSE_TOTALS_BEGIN", flush=True)
    print((out/"course_totals.csv").read_text(), end="", flush=True)
    print("B_COURSE_TOTALS_END", flush=True)
    print("B_COURSE_COMPARISONS_BEGIN", flush=True)
    print((out/"course_comparisons.csv").read_text(), end="", flush=True)
    print("B_COURSE_COMPARISONS_END", flush=True)
    require(all(r["status"]=="PASS" for r in comparisons), "course discrepancies; see comparisons")

# Fixtures are transcribed from the pre-run manual document, not simulator outputs.
MANUAL_CASES = (
    ("FIFO", "FIFO", 2, (1,1,1), (25,35,45), "ABACA"),
    ("LRU", "LRU", 2, (1,1,1), (25,35,45), "ABACA"),
    ("LFU", "LFU", 2, (1,1,1), (25,35,45), "ABCBBAC"),
    ("GDSF", "GDSF", 2, (1,1,1,1), (25,15,35,45), "ABBCBDA"),
    ("RW-CSF", "CUSTOM", 2, (1,1,1), (25,15,45), "ABB CAB".replace(" ","")),
    ("new-metrics", "FIFO", 4, (1,2,5,4), (25,35,55,45), "ABCD CDA".replace(" ","")),
)
# Independently transcribed aggregate expectations; raw rows come from frozen Markdown.
MANUAL_TOTALS = (
    (1,135,2,0,9), (2,115,1,0,9), (2,185,3,0,13),
    (2,155,3,0,13), (1,130,3,0,11), (1,245,3,2,20),
)

def manual_audit(out):
    out.mkdir(parents=True, exist_ok=True)
    # Refuse to silently derive expected rows from the actual CLI.
    frozen = (ROOT/"docs/B-manual-expected.md").read_text(encoding="utf-8")
    tables = []
    for section in frozen.split("\n## ")[1:]:
        rows = [line.strip("|").split("|") for line in section.splitlines()
                if line.startswith("|") and line.split("|")[1].isdigit()]
        if rows:
            tables.append(rows)
    require(len(tables) == 6, "six frozen tables required")
    results, comparisons, step_checks = [], [], []
    for idx, (name, policy, cap, sizes, latency, seq) in enumerate(MANUAL_CASES):
        base = out/name
        base.mkdir(exist_ok=True)
        letters = "ABCD"[:len(sizes)]
        catalog = {a:(s,l) for a,s,l in zip(letters,sizes,latency)}
        resource_fields = ("scheme","host","path","status_code","content_type","size_bytes","origin_latency_ms","cache_control")
        request_fields = ("timestamp","client_id","method","scheme","host","path")
        resources, requests = base/"resources.csv", base/"requests.csv"
        csv_write(resources, resource_fields,
                  [dict(scheme="https",host="b-audit.invalid",path="/"+a,status_code=200,
                        content_type="text/plain",size_bytes=s*1024,origin_latency_ms=l,cache_control="public")
                   for a,(s,l) in catalog.items()])
        csv_write(requests, request_fields,
                  [dict(timestamp=f"2026-01-01T00:00:{i:02d}Z",client_id="c",method="GET",
                        scheme="https",host="b-audit.invalid",path="/"+a) for i,a in enumerate(seq,1)])
        expected_rows = tables[idx]
        require(len(expected_rows) == len(seq) <= 8, f"{name}: fixture length")
        expected = []
        for step,a,result,evicted,cache,used,ms,hits,origin in expected_rows:
            expected.append(dict(step=step,resource_id=a,client_id="c",result=result,evicted=evicted,
                                 cache_contents_oldest_first=cache,cache_used_KiB=used,response_ms=ms,
                                 cumulative_origin_bytes=str(int(origin)*1024),cumulative_hits=hits))
        require("".join(e["resource_id"] for e in expected) == seq, "frozen request sequence mismatch")
        csv_write(base/"expected_events.csv", EVENT_FIELDS, expected)
        events = base/"actual_events.csv"
        cli(resources, requests, cap*1024, policy, events)
        actual_rows = parse_events(events)
        require(len(actual_rows)==len(expected), f"{name}: row count")
        for got,want in zip(actual_rows,expected):
            for f in EVENT_FIELDS:
                equal = Decimal(got[f])==Decimal(want[f]) if f in ("step","cache_used_KiB","response_ms","cumulative_origin_bytes","cumulative_hits") else got[f]==want[f]
                step_checks.append(dict(case=name,step=want["step"],field=f,actual=got[f],expected=want[f],status="PASS" if equal else "FAIL"))
        h, total_ms, ev, over, used_sum = MANUAL_TOTALS[idx]
        n = len(seq)
        total_requested = sum(catalog[a][0]*1024 for a in seq)
        origin = int(expected[-1]["cumulative_origin_bytes"])
        predicted = dict(requests=n,hits=h,misses=n-h,request_hit_rate=h/n,
                         byte_hit_rate=(total_requested-origin)/total_requested,average_response_ms=total_ms/n,
                         origin_bytes=origin,evictions=ev,oversized_requests=over,avg_cache_utilization=used_sum/(n*cap))
        actual = replay(resources,requests,events,cap*1024)
        ok = compare_metrics(actual,predicted,name+"/events",comparisons)
        summary = json.loads(cli(resources,requests,cap*1024,policy,base/"actual_summary.json",summary=True))
        summary["avg_cache_utilization"] = summary["average_cache_utilization"]
        ok &= compare_metrics(summary,predicted,name+"/summary",comparisons)
        ok &= all(r["status"]=="PASS" for r in step_checks if r["case"]==name)
        results.append(dict(case=name, **actual, status="PASS" if ok else "FAIL"))
    csv_write(out/"manual_totals.csv", ("case",*COURSE_FIELDS,"status"), results)
    csv_write(out/"manual_step_comparisons.csv", ("case","step","field","actual","expected","status"), step_checks)
    csv_write(out/"manual_metric_comparisons.csv", ("case","field","actual","expected","difference","status"), comparisons)
    print("B_MANUAL_TOTALS_BEGIN", flush=True)
    print((out/"manual_totals.csv").read_text(), end="", flush=True)
    print("B_MANUAL_TOTALS_END", flush=True)
    print(f"manual step comparisons: {len(step_checks)}; failed: {sum(r['status']=='FAIL' for r in step_checks)}", flush=True)
    print(f"manual metric comparisons: {len(comparisons)}; failed: {sum(r['status']=='FAIL' for r in comparisons)}", flush=True)
    for r in step_checks + comparisons:
        if r["status"]=="FAIL":
            print("B_MISMATCH",r,flush=True)
    require(all(r["status"]=="PASS" for r in results), "manual discrepancies; see comparisons")

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--generated", type=Path)
    parser.add_argument("--official", type=Path, default=Path("data/results/main"))
    parser.add_argument("--course", type=Path, help="audit 15 course CLI event runs into this directory")
    parser.add_argument("--manual", type=Path, help="compare six frozen manual traces against CLI")
    args = parser.parse_args()
    if not any((args.generated,args.course,args.manual)):
        parser.error("choose --generated, --course and/or --manual")
    if args.generated:
        audit(args.generated,args.official)
    if args.manual:
        manual_audit(args.manual.resolve())
    if args.course:
        course_audit(args.course.resolve())

if __name__ == "__main__":
    main()
