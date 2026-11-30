#!/usr/bin/env python3
"""Summarize PERIOD-only overhead measurement (RQ3 replica, PERIOD arm).

Reads the raw CSV produced by rq3_overhead.sh. The shell script had a float
comparison bug that zeroed the slowdown column; here we recompute all derived
columns from the raw measurements (native_ns_median, schedules, period_total_s).
"""
import csv, json, os, statistics, sys

HERE = os.path.dirname(os.path.abspath(__file__))
CSV = os.path.join(HERE, "rq3-overhead-raw", "overhead.csv")
OUT_CSV = os.path.join(HERE, "rq3_period_overhead_summary.csv")
OUT_JSON = os.path.join(HERE, "rq3_period_overhead.json")

rows = []
with open(CSV, newline="", encoding="utf-8") as f:
    for r in csv.DictReader(f):
        prog = r["program"]
        try:
            native_ns = float(r["native_ns_median"])
            sched = float(r["schedules"])
            total_s = float(r["period_total_s"])
            M = float(r["keypoints_M"])
        except (ValueError, TypeError):
            rows.append({"program": prog, "status": "error", "raw": r})
            continue
        if native_ns <= 0 or sched <= 0 or total_s <= 0:
            rows.append({"program": prog, "status": "error", "raw": r})
            continue
        per_sched_us = total_s * 1_000_000 / sched
        slowdown = per_sched_us * 1000 / native_ns
        rows.append({
            "program": prog,
            "status": "ok",
            "native_ns_median": native_ns,
            "keypoints_M": M,
            "schedules": sched,
            "period_total_s": round(total_s, 5),
            "period_per_sched_us": round(per_sched_us, 2),
            "slowdown": round(slowdown, 1),
        })

ok = [r for r in rows if r["status"] == "ok"]
errs = [r for r in rows if r["status"] != "ok"]

print(f"parsed {len(rows)} rows: {len(ok)} ok, {len(errs)} error")
if ok:
    slows = [r["slowdown"] for r in ok]
    print(f"slowdown range: {min(slows):.1f}x - {max(slows):.1f}x")
    print(f"median slowdown: {statistics.median(slows):.1f}x")

with open(OUT_CSV, "w", newline="", encoding="utf-8") as f:
    cols = ["program", "status", "native_ns_median", "keypoints_M", "schedules",
            "period_total_s", "period_per_sched_us", "slowdown"]
    w = csv.DictWriter(f, fieldnames=cols, extrasaction="ignore")
    w.writeheader()
    for r in rows:
        w.writerow(r)

payload = {
    "method": "PERIOD-only overhead estimate (paper RQ3 / Fig.7, PERIOD arm)",
    "native_baseline": "Dry_Run=1 DBDS_Run=0, shared-memory si->time (ns), 10 reps median",
    "period_controlled": "run_PDS.py -o -y -d 3 -f 200, 3 reps, wall-clock / schedules",
    "slowdown_formula": "(period_total_s / schedules) / native_ns_median",
    "note": "WSL2 kernel 6.18; not comparable to paper's native-Ubuntu numbers or other CCT tools",
    "results": rows,
}
with open(OUT_JSON, "w", encoding="utf-8") as f:
    json.dump(payload, f, indent=2, ensure_ascii=False)

print("wrote", OUT_CSV)
print("wrote", OUT_JSON)
