"""Build the RQ2 comparison CSV from archived PERIOD logs, Table 2 and optional reviewed runs."""
import argparse
import csv
from pathlib import Path
from statistics import mean, stdev

from summarize_claims import parse_experiment_log

ROOT = Path(__file__).resolve().parents[1]
BUNDLE = Path("results/rq-rq2-20261126T190054Z-1")
OUT = ROOT / "results/rq2-comparison"
PAPER = "https://wcventure.github.io/pdf/ICSE2022_PERIOD.pdf#page=9"
METHODS = ["PERIOD", "IPB", "IDB", "DFS", "PCT", "Random", "Maple"]
# Table 2, in METHODS order: first detection, total schedules, buggy schedules, detected.
TABLE = {
    "account": [(2,65,26,1),(3,70,13,1),(4,43,6,1),(3,28,4,1),(5,None,2396,1),(8,None,1177,1),(None,80,None,1)],
    "bluetooth_driver": [(9,205,9,1),(7,92,9,1),(7,92,9,1),(36,177,10,1),(700,None,85,1),(8,None,648,1),(None,57,None,0)],
    "circular_buffer": [(17,871,207,1),(26,806,363,1),(42,623,219,1),(20,3991,2043,1),(11,None,842,1),(1,None,9110,1),(None,58,None,0)],
}
FIELDS = ("program method local_rep local_status local_detected local_first_bug local_total_schedules "
          "local_buggy_schedules local_schedule_budget local_timeout_s local_source paper_detected "
          "paper_first_bug paper_total_schedules paper_buggy_schedules paper_source").split()


def reviewed(path):
    if not path:
        return {}
    with path.open() as stream:
        records = list(csv.DictReader(stream))
    result = {}
    for r in records:
        key = r["program"], r["method"], int(r["local_rep"])
        if key in result or key[0] not in TABLE or key[1] not in METHODS[1:] or key[2] not in (1, 2, 3):
            raise ValueError("Invalid or duplicate run: %r" % (key,))
        if r["local_status"] not in {"complete", "time_limit", "schedule_limit", "tool_error"}:
            raise ValueError("Unknown status: %r" % (key,))
        # Source paths are relative to the repository; empty metrics indicate unavailable evidence.
        source = Path(r["local_source"])
        if source.is_absolute() or ".." in source.parts or not (ROOT / source).is_file():
            raise ValueError("Missing repository-relative evidence: %s" % source)
        if r["local_status"] == "tool_error" and any(r.get(f) for f in FIELDS[4:8]):
            raise ValueError("Tool failures must not carry measured outcomes")
        if r["local_status"] != "tool_error":
            if r["local_detected"] not in {"0", "1"}:
                raise ValueError("Expected binary detection outcome")
            first = r["local_first_bug"]
            if first and (not int(first) >= 1 or r["local_detected"] != "1"):
                raise ValueError("Invalid first detection")
            total = r["local_total_schedules"]
            buggy = r["local_buggy_schedules"]
            if total and (int(total) < 0 or (first and int(first) > int(total))):
                raise ValueError("Invalid total")
            if buggy and (int(buggy) < 0 or (total and int(buggy) > int(total)) or bool(int(buggy)) != bool(int(r["local_detected"]))):
                raise ValueError("Invalid buggy schedule count")
        result[key] = {f: r.get(f, "") for f in FIELDS[3:11]}
    return result


def make_rows(extra):
    with (ROOT / BUNDLE / "rq2_summary.csv").open() as stream:
        archived = {r["program"]: r for r in csv.DictReader(stream)}
    for prog, refs in TABLE.items():
        checks = []
        for method, (pf, pt, pb, found) in zip(METHODS, refs):
            for rep in (1, 2, 3):
                row = dict(program=prog, method=method, local_rep=rep, local_status="not_run",
                           paper_detected=found, paper_first_bug=pf, paper_total_schedules=pt,
                           paper_buggy_schedules=pb, paper_source=PAPER)
                if method == "PERIOD":
                    source = BUNDLE / "rq2" / ("%s-rep%d.log" % (prog, rep))
                    obs = parse_experiment_log(ROOT / source, 10000)
                    first = obs["first_bug_by_type"].get("assertion")
                    if not (obs["completed"] and obs["exit_code"] == 0 and first and obs["timeouts"] == 0
                            and obs["bug_types"].get("assertion") == obs["buggy_interleavings"]):
                        raise ValueError("Unexpected PERIOD evidence: %s" % source)
                    checks.append((first, obs["schedules"], obs["buggy_interleavings"]))
                    row.update(local_status="complete", local_detected=1, local_first_bug=first,
                               local_total_schedules=obs["schedules"], local_buggy_schedules=obs["buggy_interleavings"],
                               local_schedule_budget=10000, local_timeout_s=240, local_source=source.as_posix())
                else:
                    row.update(extra.get((prog, method, rep), {}))
                yield row
        first, total, buggy = zip(*checks)
        recomputed = (mean(first), stdev(first), mean(total), stdev(total), mean(buggy))
        fields = "first_error_mean first_error_stdev schedules_mean schedules_stdev buggy_interleavings_mean".split()
        if any(round(value, 2) != float(archived[prog][field]) for value, field in zip(recomputed, fields)):
            raise ValueError("Mismatch with archived summary for " + prog)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--reviewed", type=Path, help="CSV of validated baseline records, using the local fields")
    parser.add_argument("--output", type=Path, default=OUT / "rq2_results.csv")
    args = parser.parse_args()
    rows = list(make_rows(reviewed(args.reviewed)))
    args.output.parent.mkdir(parents=True, exist_ok=True)
    with args.output.open("w", newline="") as stream:
        writer = csv.DictWriter(stream, FIELDS, lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)
