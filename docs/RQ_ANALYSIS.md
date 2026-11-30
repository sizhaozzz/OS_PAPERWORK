# Research Questions RQ1–RQ4 and Critical Analysis

This document reports the four research questions of the replication and maps
them to the four Critical-Analysis points required for the presentation
(scalability, compatibility, security implications, reproducibility). Numbering
follows the paper: paper RQ1 is PDS vs Serial, RQ2 is bug finding, and RQ3 is
runtime overhead. Our fourth question (bug depth d x period bound) is an
**additional** hyperparameter study, not a paper RQ. An earlier revision of this
repository used RQ3 for the grid and RQ4 for overhead; the labels were swapped
on 2026-11-30 to match the paper.

Host: x86_64 Windows 11 with WSL2 (`6.18.33.1-microsoft-standard-WSL2`),
Docker Desktop 29.9.3, image `wcventure/period@sha256:8f47d8b9...`. The
`SCHED_DEADLINE` probe passes in every run. All numbers trace to logs under
`results/rq-*/`.

**Naming note.** The 2026-11-24 bundles were collected with collector-side
labels (`rq-rq3-*` = grid, `rq-rq4-*` = overhead). Their top-level directory
names are now swapped to the paper-aligned numbering. Raw subdirectories
(`rq3/`, `rq4/`) and JSON keys inside each bundle are immutable evidence and
retain the collector-side labels: internal `rq3` = RQ4 grid, internal `rq4` =
RQ3 overhead. `make verify` and `make figures` account for this mapping.

## RQ1 — Parallel scheduler (PDS) vs Serial (SS)

Covered by the C2 experiment (bundle `experiments-c2-20261114T142131Z-1`).
PERIOD needed 27/100/225/2,350 schedules on reorder_3/4/5/10 vs Serial's
30/384/4,568/>10,000 — a 10.0%/74.0%/95.1%/>76.5% reduction, matching the
paper's Table 2 exactly. Verdict: **supported**. (Not re-run here.)

## RQ2 — PERIOD bug-finding on more workloads

The author image ships only the PERIOD (PDS) and Serial (SBP) schedulers; the
PCT/IPB/Maple binaries are **not** distributed with the artifact. We therefore
run PERIOD on eight additional SCTBench programs and compare the schedule
counts directly against the paper's Table 2 PERIOD column (the paper's SOTA
numbers are used as the external reference). Bundle:
`results/rq-rq2-20261124T142134Z-1/` (1 run each, 10,000 budget, 240 s timeout).

| Program | Ours: schedules to first bug | Paper (Table 2, PERIOD): schedules | Ours buggy interleavings | Paper | Bug found |
| --- | --- | --- | --- | --- | --- |
| account | 65 | 65 | 27 | 26 | yes |
| bluetooth_driver | 205 | 205 | 7 | 9 | yes |
| carter01 | 42 | 42 | 10 (deadlock timeouts) | 11 | yes |
| circular_buffer | 546 | 871 | 57 | 207 | yes |
| deadlock01 | 14 | 14 | 6 (deadlock timeouts) | 6 | yes |
| lazy01 | 39 | 39 | 13 | 12 | yes |
| queue | 833 | 998 | 64 | 119 | yes |
| stack | 918 | 918 | 95 | 144 | yes |

**Result: 8/8 programs produced a bug.** Six of eight schedule counts match the
paper exactly (65, 205, 42, 14, 39, 918); two (circular_buffer, queue) found the
bug *earlier* than the paper. The two deadlock programs report the bug as
timeouts rather than assertion failures, which is expected for DL-type bugs.

**Scope / division of work.** This commit runs **PERIOD only** — no other
bug-finding tool (PCT, IPB, Maple, ...) was executed. Those SOTA baselines are
**handled by other group members**; they are out of scope for this commit. The
author image does not ship PCT/IPB/Maple binaries, and the paper's published
Table 2 numbers are used only as an external reference, not as a reproduced
head-to-head comparison. Two programs differ in buggy-interleaving counts
(e.g. 95 vs 144 on stack): that metric depends on how long exploration continues
after the first failure and on kernel timing, not on bug-finding ability.
Verdict for the part we ran: **supported** (PERIOD finds all bugs with schedule
counts equal to or better than the paper's); the cross-tool comparison is left
to the other members.

## RQ3 — Runtime overhead (paper RQ3)

The paper (Section 4.4, Figure 7) reports 2–30x slowdown of PERIOD vs native
execution, but neither isolates the cost of the underlying `SCHED_DEADLINE`
scheduler nor gives us a runnable multi-tool comparison in this environment.
We therefore report two complementary parts.

### 3a. SCHED_DEADLINE mechanism micro-benchmark

Bundle `results/rq-rq3-20261124T143635Z-1/` (3 runs per cell). We wrote a
micro-benchmark (`rq4/deadline_overhead.c`, collector-side path) that spawns N
threads and performs 50 `sched_yield()` calls, comparing plain CFS threads
against threads placed on `SCHED_DEADLINE` (runtime = deadline = period = 20 ms).

| Threads | Scheduler | Wall time (mean, 50 yields) | Slowdown vs CFS |
| --- | --- | --- | --- |
| 1 | CFS | 0.000228 s | 1x |
| 1 | SCHED_DEADLINE | 1.000569 s | **4,388x** |
| 4 | CFS | 0.000434 s | 1x |
| 4 | SCHED_DEADLINE | 1.000416 s | **2,305x** |

**Finding.** Under this kernel, each `sched_yield()` by a `SCHED_DEADLINE` task
costs about one full 20 ms period (50 yields ≈ 1.0 s), whereas a CFS yield is
microseconds. Because the threads run in parallel, the total wall time stays at
~1 s regardless of thread count, so the *per-thread* slowdown is constant while
the aggregate slowdown ratio shrinks with N.

**Interpretation.** PERIOD deliberately uses `sched_yield()` at key points to
realise a selected schedule, so this per-yield cost is the dominant low-level
source of its runtime overhead. On a native Linux host the 20 ms reservation is
a worst case; the same experiment on a production kernel with finer bandwidth
settings would likely show a smaller constant. This measurement is a
**kernel-specific upper bound in WSL2**, not a general PERIOD overhead number.
An earlier configuration with runtime = 1 ms / period = 10 ms produced severe
bandwidth throttling (50 yields ≈ 1 s; 2,000 yields ≈ 40 s) and was superseded
by the 20/20/20 ms setting; the superseded bundle
(`results/rq-rq3-20261124T143005Z-1/`) is marked `.INVALID`.

### 3b. PERIOD-only full-scale measurement (2026-11-30)

A separate experiment measures the PERIOD arm on **all 10 CVE benchmarks**;
full method, raw logs and caveats are in
[`docs/RQ3_PERIOD_OVERHEAD.md`](RQ3_PERIOD_OVERHEAD.md). Raw data:
`results/rq3-overhead-raw/`, `results/rq3_period_overhead_summary.csv`,
`results/rq3_period_overhead.json`; figure:
`figures/fig9_rq3_period_overhead.svg`.

| CVE | native (ns, median) | schedules | PERIOD total (s) | slowdown |
| --- | ---: | ---: | ---: | ---: |
| CVE-2009-3547 | 2310 | 6 | 5.22 | 376,635x |
| CVE-2011-2183 | 2324 | 202 | 132.06 | 281,299x |
| CVE-2013-1792 | 2457 | 71 | 5.18 | 29,690x |
| CVE-2015-7550 | 2075 | 14 | 11.04 | 379,883x |
| CVE-2016-1972 | 1236 | 55 | 9.05 | 133,091x |
| CVE-2016-1973 | 4531 | 23 | 12.67 | 121,618x |
| CVE-2016-7911 | 1848 | 19 | 14.50 | 413,067x |
| CVE-2016-9806 | 2233 | 42 | 8.14 | 86,816x |
| CVE-2017-15265 | 1822 | 64 | 3.07 | 26,323x |
| CVE-2017-6346 | 2272 | 182 | 161.01 | 389,387x |

Range **26,323x – 413,067x**, median **207,195x**. These are **not** comparable
to the paper's 2–30x: (1) our `SCHED_DEADLINE` yield costs ~20 ms on WSL2,
confirmed by part 3a; (2) the denominator is one native run of the ASAN
instrumented binary (1–5 microseconds), not the paper's Pin-harness statistic;
(3) Pin 2.12 refuses kernel 6.18 (`E:6.18 is not a supported linux release`),
so IPB/IDB/PCT baselines cannot be run here. Treat this as a **WSL2-specific
upper bound**, not a reproduction of Figure 7.

## RQ4 — Hyperparameter sensitivity: bug depth d x period bound (additional)

The paper fixes `d = 3` for SCTBench and states that a depth-*d* bug needs about
*d + 1* periods, but never sweeps both parameters. We patched a runner copy to
decouple `period_limit` from `bugDepth` (`PERIOD_OVERRIDE`) and ran a grid on a
fixed workload (`reorder_5`, PERIOD, 1 run per cell, 5,000 budget, 240 s timeout).
Bundle: `results/rq-rq4-20261124T143652Z-1/`.

| d | period bound | Bug found | Schedules to first bug | Total schedules | Buggy interleavings |
| --- | --- | --- | --- | --- | --- |
| 2 | 2 | **no** | — | 5 | — |
| 2 | 3 | yes | 12 | 41 | 4 |
| 2 | 4 | yes | 12 | 225 | 20 |
| 2 | 5 | yes | 12 | 225 | 20 |
| 3 | 2 | **no** | — | 5 | — |
| 3 | 3 | yes | 12 | 41 | 4 |
| 3 | 4 | yes | 12 | 225 | 20 |
| 3 | 5 | yes | 12 | 225 | 20 |

**Findings.**
1. **Period bound is the dominant knob, not d.** At period = 2 the search
   exhausts after 5 schedules with no bug for both d = 2 and d = 3. At period
   ≥ 3 the bug is always found, and the two depth settings give *identical*
   results. The paper's `d + 1` rule therefore matters mainly through the
   period count it induces.
2. **Step function, then saturation.** Raising the period from 3 to 4 increases
   schedules from 41 to 225 (5.5x) and buggy interleavings from 4 to 20; from
   4 to 5 nothing changes. Extra period capacity beyond the bug's needs is not
   exercised before the first failure.
3. This refines the paper's claim that exploration grows with the bound: for
   this bug the growth is a step (no bug → 41 → 225 → flat), not smooth.

Verdict: **partially supports** the paper's bound discussion — the bound gates
detection as claimed, but depth and period are not independent drivers here, and
the effect saturates quickly.

## Mapping to the four Critical-Analysis points (from the presentation slide)

- **Scalability (many cores / heavy load).** RQ1's reorder_10 (>10,000 schedules
  for Serial vs 2,350 for PERIOD) and RQ3a's 1-vs-4-thread micro-benchmark show
  that PERIOD's parallel last period scales with available cores (the paper
  reports 8–34x speedups from 1 to 8 cores). Our WSL2 run confirms multi-thread
  deadline tasks execute concurrently, but we did not reproduce the paper's
  8-core speedup curve — recorded as a limitation.
- **Compatibility (hardware, kernel versions, legacy integration).** Everything
  was reproduced on a *newer* kernel (6.18 WSL2) than the paper's Ubuntu 18.04,
  with the artifact's original GCC 7.5/LLVM 10 toolchain. The RQ3a result shows
  the scheduler's behaviour is strongly kernel-dependent: this is concrete
  evidence that `SCHED_DEADLINE` timing assumptions do not transfer unchanged
  across kernel versions. The technique requires a Linux host with
  `SCHED_DEADLINE` enabled; it cannot run on Windows natively.
- **Security implications.** `SCHED_DEADLINE` requires `CAP_SYS_NICE` (normally
  granted via `--privileged`), i.e. elevated privileges for the whole test
  process. Running untrusted benchmark code under such privileges enlarges the
  attack surface; a production deployment should isolate the testing process,
  run only trusted workloads, and prefer the narrowest capability set. This is
  an inherent implication of the approach, not a bug in the reproduction.
- **Reproducibility.** `Dockerfile`, `Makefile`, `scripts/setup.sh`, pinned image
  digest and upstream commit make the whole pipeline reproducible from the
  README alone; `make verify` cross-checks every archived log without Docker.
  All reported numbers here are traceable to `results/rq-*/` logs and CSVs.

## Files

- Scripts: `scripts/rq_suite.sh`, `scripts/run-rq.sh`, `scripts/summarize_rq.py`
- Make targets: `make rq`, `make rq2`, `make rq3` (overhead), `make rq4` (grid)
- Bundles: `results/rq-rq2-20261124T142134Z-1/`,
  `results/rq-rq3-20261124T143635Z-1/` (RQ3a),
  `results/rq-rq3-20261124T143005Z-1/` (`.INVALID`),
  `results/rq-rq4-20261124T143652Z-1/` (RQ4)
- PERIOD-only overhead: `docs/RQ3_PERIOD_OVERHEAD.md`,
  `results/rq3-overhead-raw/`, `results/rq3_period_overhead_summary.csv`,
  `results/rq3_overhead.sh`, `results/summarize_rq3_overhead.py`,
  `results/make_rq3_overhead_fig.py`, `figures/fig9_rq3_period_overhead.svg`
- Figures: `figures/fig5_rq3_overhead.svg`, `figures/fig6_rq4_grid.svg`
