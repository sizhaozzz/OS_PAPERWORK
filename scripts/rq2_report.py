"""Render the small-batch figure and Markdown summary using only rq2_results.csv."""
import csv
import sys
from collections import defaultdict, Counter
from pathlib import Path
from statistics import mean, stdev

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.lines import Line2D
from matplotlib.ticker import FixedLocator, FixedFormatter, NullLocator

matplotlib.rcParams.update({"svg.fonttype": "none", "svg.hashsalt": "period-rq2", "font.family": "DejaVu Sans"})
VALID = {"complete", "time_limit", "schedule_limit"}
BLUE, INK, SOFT = "#00716b", "#14293d", "#587084"


def fmt(n):
    return ("%.2f" % n).rstrip("0").rstrip(".")


def values(rows, key):
    return [float(r[key]) for r in rows if r["local_status"] in VALID and r[key] != ""]


def stats(seq):
    if not seq:
        return "—"
    return fmt(mean(seq)) + (" ± " + fmt(stdev(seq)) if len(seq) > 1 else "")


def render(path):
    with path.open() as stream:
        records = list(csv.DictReader(stream))
    groups = defaultdict(list)
    for r in records:
        groups[r["program"], r["method"]].append(r)
    programs = list(dict.fromkeys(r["program"] for r in records))
    methods = list(dict.fromkeys(r["method"] for r in records))
    counts = Counter(r["local_status"] for r in records)
    valid = sum(counts[k] for k in VALID)
    hits = sum(r["local_detected"] == "1" for r in records if r["local_status"] in VALID)
    paper_cols = ["paper_detected", "paper_first_bug", "paper_total_schedules", "paper_buggy_schedules", "paper_source"]
    for rows in groups.values():
        if len({tuple(r[k] for k in paper_cols) for r in rows}) != 1:
            raise ValueError("Inconsistent Table 2 data across replicate slots")

    fig, axes = plt.subplots(1, len(programs), figsize=(12, 5.35), sharey=True)
    fig.subplots_adjust(left=.086, right=.971, top=.71, bottom=.23, wspace=.28)
    fig.text(.035,.938,"Schedules to first bug", fontsize=24, weight="bold", color=INK)
    fig.text(.035,.871,f"SCTBench  /  {valid} local runs with outcomes  /  {len(records)} planned runs", fontsize=11, color=SOFT)
    points = [float(r["paper_first_bug"]) for r in records if r["paper_first_bug"]]
    points += [float(r["local_first_bug"]) for r in records if r["local_first_bug"]]
    xmax = max(1000, max(points)*1.6)
    for ax, p in zip(axes, programs):
        ax.set_title(p, fontsize=12, weight="bold", loc="left", color=INK, pad=9)
        ax.set_xscale("log")
        ax.set_xlim(.77, xmax)
        ax.set_ylim(len(methods)-.5,-.6)
        ax.xaxis.set_major_locator(FixedLocator([1,10,100,1000]))
        ax.xaxis.set_major_formatter(FixedFormatter(["1","10","100","1,000"]))
        ax.xaxis.set_minor_locator(NullLocator())
        ax.set_yticks(range(len(methods)), methods)
        ax.tick_params(axis="both",labelsize=9, length=0,pad=5, colors=SOFT)
        ax.grid(axis="x",color="#dbe2e6",linewidth=.7)
        ax.set_axisbelow(True)
        for sp in ax.spines.values():
            sp.set_visible(False)
        for y, method in enumerate(methods):
            rows = groups[p,method]
            pf = rows[0]["paper_first_bug"]
            seq = values(rows,"local_first_bug")
            if pf:
                ypos = y+.18 if seq else y
                ax.plot(float(pf),ypos,"o",mfc="white",mec=INK,ms=6)
                ax.annotate(pf,(float(pf),ypos),xytext=(6,0), textcoords="offset points",va="center",fontsize=8,color=INK)
            else:
                outcome = "found" if rows[0]["paper_detected"]=="1" else "not found"
                ax.text(1,y+.16 if seq else y, "Table 2: "+outcome, va="center",fontsize=8,color=SOFT)
            if seq:
                avg=mean(seq)
                err=stdev(seq) if len(seq)>1 else 0
                ax.errorbar(avg,y-.21,xerr=[[min(err,avg-.78)],[err]],fmt="D",ms=5,color=BLUE,capsize=2)
                ax.annotate(fmt(avg),(avg,y-.21),xytext=(5,3),textcoords="offset points",fontsize=8,color=BLUE)
    fig.legend(handles=[Line2D([],[],marker="D",ls="",color=BLUE,label="Local mean ± sample SD"),
                        Line2D([],[],marker="o",ls="",mfc="white",color=INK,label="Paper Table 2")],
               loc="upper right",bbox_to_anchor=(.978,.974),frameon=False,fontsize=9)
    fig.text(.5,.119,"Completed schedule index (log scale)",ha="center",fontsize=10,color=INK)
    fig.text(.035,.041,"A missing local marker means no numeric first-bug observation. Maple reports detection and total schedules in Table 2.",fontsize=9,color=SOFT)
    fig.savefig(path.with_name("rq2_first_bug.svg"),metadata={"Date":None,"Title":"RQ2 · Schedules to first bug"})
    plt.close(fig)

    lines=["# RQ2 · Bug detection on three SCTBench programs","",
           f"The local batch has **{hits} detections in {valid} runs with measured outcomes**. "
           f"Of the {len(records)} planned run slots, {counts['not_run']} are unexecuted and "
           f"{counts['tool_error']} have tool errors. The comparison below uses the paper’s Table 2 as an external reference.","",
           "![Schedules to first bug](rq2_first_bug.svg)","","## PERIOD replication","",
           "| Program | Detected | First bug, by repetition | First bug, mean ± SD | Paper first | Total schedules, mean ± SD | Paper total | Buggy schedules, mean ± SD | Paper buggy |",
           "|---|---:|---|---:|---:|---:|---:|---:|---:|"]
    for p in programs:
        rows=groups[p,"PERIOD"]
        fs=values(rows,"local_first_bug")
        ts=values(rows,"local_total_schedules")
        bug=values(rows,"local_buggy_schedules")
        ref=rows[0]
        detect=values(rows,"local_detected")
        lines.append(f"| {p} | {int(sum(detect))}/{len(detect)} | {', '.join(map(fmt,fs))} | {stats(fs)} | {ref['paper_first_bug']} | {stats(ts)} | {ref['paper_total_schedules']} | {stats(bug)} | {ref['paper_buggy_schedules']} |")
    lines+=["","### What changed across runs",""]
    for p in programs:
        rows=groups[p,"PERIOD"]
        fs=values(rows,"local_first_bug")
        ts=values(rows,"local_total_schedules")
        if fs and ts:
            delta=mean(fs)-float(rows[0]["paper_first_bug"])
            diff=mean(ts)-float(rows[0]["paper_total_schedules"])
            first="matched the published first-bug index" if delta==0 else f"reached the bug {fmt(abs(delta))} schedules {'later' if delta>0 else 'earlier'} on average"
            total="matched the paper" if diff==0 else f"differed from the paper by {diff:+.0f} schedules"
            lines.append(f"- **{p}** {first}. Its mean total of {fmt(mean(ts))} {total}.")
    lines+=["","## Six baseline methods","",
            "Each cell gives **local first-bug mean / published first-bug index**. A dash marks an unavailable index. Maple’s published cell gives the detection outcome and total schedules explored.","",
            "| Method | "+" | ".join(programs)+" |","|---|"+"---:|"*len(programs)]
    for method in methods:
        if method=="PERIOD":
            continue
        cells=[]
        for p in programs:
            rows=groups[p,method]
            ref=rows[0]
            external=ref["paper_first_bug"] or (("found" if ref["paper_detected"]=="1" else "not found")+", "+ref["paper_total_schedules"]+" total")
            seq=values(rows,"local_first_bug")
            cells.append((fmt(mean(seq)) if seq else "—")+" / "+external)
        lines.append("| "+method+" | "+" | ".join(cells)+" |")
    baseline_valid=sum(r["local_status"] in VALID for r in records if r["method"]!="PERIOD")
    lines+=["",f"Validated local baseline runs: **{baseline_valid}**. The published baseline values alone cannot establish a local cross-tool ranking.",
            "","## Reading the data","",
            "- One CSV row represents one planned local repetition. The paper fields repeat within a program–method pair and count as one reference observation. Empty fields represent unavailable measurements. A recorded zero detection requires an actual run.",
            "- First bug is the 1-based schedule index of the first target failure. Total schedules cover the entire exploration. Buggy schedules count failing interleavings, including later failures. A first-bug mean uses detections with a known index. Error bars show sample SD (n − 1).",
            "- The PERIOD batch used 3 repetitions per program, a 10,000-schedule limit and a 240-second timeout. The paper describes 10 invocations per program and a schedule budget of 10,000 in §4.1.3. No per-run variation is available from Table 2.",
            "- The included compatibility log records a Pin startup failure on the analysis host. No benchmark ran in that check. Default Maple profiling and active testing use a different stopping rule from systematic exploration.",
            "","## Sources and regeneration","",
            "[Experiment CSV](rq2_results.csv) · [Local Pin check](evidence/runtime-check/batch.log) · [Benchmark compilation log](evidence/runtime-check/benchmark-build.log) · "
            "[Original PERIOD logs](../rq-rq2-20261126T190054Z-1/rq2/) · [Wen et al., Table 2]("+records[0]["paper_source"]+")",
            "","Rebuild from the archived evidence with Python 3 and Matplotlib (tested with Matplotlib 3.10.8). To render an existing CSV, run only the second command.","","\x60\x60\x60sh",
            "python3 scripts/rq2_collect.py",
            "python3 scripts/rq2_report.py results/rq2-comparison/rq2_results.csv","```","",
            "## Baseline execution and evidence","",
            "The [baseline script](../../scripts/run-rq2-baselines.sh) targets a legacy x86-64 Linux guest, with Python 2, GNU make, GCC/G++, protobuf 2.4.1 and the realtime permissions required by Maple. SCTBench uses its bundled Pin. The separate idiom Maple checkout requires a compatible Pin kit (revision 62732 or later). The guest run remains unverified.","",
            "Source revisions: [SCTBench d59ab26](https://github.com/mc-imperial/sctbench/tree/d59ab26ddaedcd575ffb6a1f5e9711f7d6d2d9f2) and [idiom Maple 14b2769](https://github.com/jieyu/maple/tree/14b2769a07473f9eca6ea1bc7f57bbefe1db46f4). Set the three paths below to the prepared checkouts and Pin kit. The output directory must be new.","",
            "```sh","SCT_ROOT=$HOME/sctbench IDIOM_MAPLE_ROOT=$HOME/maple IDIOM_PIN_HOME=$HOME/pin-idiom bash scripts/run-rq2-baselines.sh /vagrant/rq2-baselines-01","```","",
            "The driver builds the three benchmark binaries, records ten race profiles per program, then runs three repetitions per method. DFS, IPB, IDB, PCT and Random share a 10,000-execution ceiling and 240-second exploration budget per repetition. The IPB/IDB allowance includes repeated executions across bounds 0–3. PCT uses depth 3. PCT and Random use seeds 1, 2 and 3. Maple runs its default profiling and active stages under a 240-second limit; its schedule budget is unspecified.","",
            "The batch log and attempts.csv record setup, driver exit codes and raw log locations. Confirm the target assertion in a raw log before recording a detection. A controller failure, startup failure or missing log supplies no bug outcome. For bounded methods, document how repeats affect the chosen first-bug index before comparing with Table 2.","",
            "To incorporate a reviewed batch, copy its evidence under the repository. Supply a CSV with the first eleven columns of rq2_results.csv (program through local_source), including a repository-relative log path per observation. Run `python3 scripts/rq2_collect.py --reviewed reviewed.csv` followed by the plotting command above. Unexecuted slots remain empty.",""]
    path.with_name("RQ2_SUMMARY.md").write_text("\n".join(lines),encoding="utf-8")


if __name__ == "__main__":
    render(Path(sys.argv[1]))
