# PERIOD-only overhead measurement (paper RQ3, PERIOD arm only)

This document reports a **full-scale, PERIOD-only** runtime-overhead measurement
on all 10 CVE benchmarks. It is *not* a reproduction of the paper's Figure 7,
and the numbers are deliberately not presented as such. The reasons are stated
plainly in section 4.

All raw logs and CSVs are under `results/rq3-overhead-raw/`. The measurement ran
on 2026-11-30 inside the pinned author image
`wcventure/period@sha256:8f47d8b9...`, WSL2 kernel `6.18.33.1-microsoft-standard-WSL2`.

## 1. What was measured

Paper RQ3 (Section 4.4, Figure 7) asks: *how much slower is a CCT technique than
native execution during testing?* The paper compares PERIOD against IPB, IDB
and PCT, and reports 2–30x slowdown for PERIOD versus 10–500x for the others.

The author image only ships PERIOD (PDS) and its Serial (SBP) variant. The
comparison tools are published separately (`mc-imperial/sctbench` for
IPB/IDB/DFS/PCT/Random, `jieyu/maple` for Maple), but every one of them depends
on **Pin 2.12 (2013)** for binary instrumentation. We built a Pin tool
successfully after patching its gcc-ABI check, but Pin refuses to start on this
kernel:

```
E:6.18 is not a supported linux release   (exit 255)
```

This matches the SCTBench README ("Requires kernel version <= 3.x due to PIN").
So the multi-tool Figure 7 comparison is **not runnable in this environment**.
What we *can* run is the PERIOD arm alone, which is what this document reports.

## 2. Method

For each of the 10 CVE benchmarks in `evaluation/ConVul-CVE-Benchmarks/`:

1. **Compile** with the author's `build.sh` (wllvm + SVF static analysis +
   `dbds-clang-fast++ -fsanitize=address`), unchanged.
2. **Native baseline**: run the instrumented binary once with
   `Dry_Run=1 DBDS_Run=0 NO_Trace=1`. In this mode the instrumentation's
   constructor/destructor bracket the program body with `system_clock::now()`
   and write the elapsed nanoseconds into shared-memory field `si->time`.
   10 repetitions, median taken.
3. **PERIOD controlled**: run `run_PDS.py -o -y -d 3 -f 200 <binary>`.
   `-o` is the author's `overhead-testing` flag (stop recording errors, keep
   exploring); `-d 3` is the paper's SCTBench bug-depth setting. 3 repetitions.
   Record total wall-clock time and the number of schedules explored (`Round`).
4. **Slowdown estimate**: `slowdown = (total_time / schedules) / native_time`,
   i.e. average wall-clock per controlled schedule divided by one native run.

The `-o` mode explores until the schedule space is exhausted or the 200-schedule
cap is reached; schedule counts therefore differ per program (6 to 202).

## 3. Results

| CVE | native (ns, median) | keypoints M | schedules | PERIOD total (s) | per schedule (us) | slowdown |
|---|---:|---:|---:|---:|---:|---:|
| CVE-2009-3547 | 2310 | 2 | 6 | 5.22 | 870027 | 376,635x |
| CVE-2011-2183 | 2324 | 22 | 202 | 132.06 | 653738 | 281,299x |
| CVE-2013-1792 | 2457 | 8 | 71 | 5.18 | 72949 | 29,690x |
| CVE-2015-7550 | 2075 | 3 | 14 | 11.04 | 788257 | 379,883x |
| CVE-2016-1972 | 1236 | 9 | 55 | 9.05 | 164500 | 133,091x |
| CVE-2016-1973 | 4531 | 5 | 23 | 12.67 | 551052 | 121,618x |
| CVE-2016-7911 | 1848 | 4 | 19 | 14.50 | 763347 | 413,067x |
| CVE-2016-9806 | 2233 | 5 | 42 | 8.14 | 193860 | 86,816x |
| CVE-2017-15265 | 1822 | 11 | 64 | 3.07 | 47960 | 26,323x |
| CVE-2017-6346 | 2272 | 10 | 182 | 161.01 | 884687 | 389,387x |

Range: **26,323x – 413,067x**, median **207,195x**.

Figure: `figures/fig9_rq3_period_overhead.svg` (log10 scale).

Reproduce:
```bash
docker run -d --name period-rq3 --privileged --cpuset-cpus="0-15" \
  wcventure/period@sha256:8f47d8b9... tail -f /dev/null
# compile readshm helper and copy results/rq3_overhead.sh into /tmp, then:
docker exec period-rq3 bash -lc 'cd /workdir/PERIOD && bash /tmp/rq3_overhead.sh'
python3 -B results/summarize_rq3_overhead.py
python3 -B results/make_rq3_overhead_fig.py
```

## 4. How to read these numbers — do NOT compare them to the paper's 2–30x

Our slowdowns are roughly **four orders of magnitude larger** than the paper's.
That gap is real and reproducible, but it is an artefact of the environment and
the measurement definition, **not** evidence that PERIOD is a bad technique.

There are three reasons, in decreasing order of importance:

1. **WSL2's SCHED_DEADLINE is pathologically expensive here.** Our RQ3a
   micro-benchmark measured a single `sched_yield()` under SCHED_DEADLINE at
   ~20 ms (a full reservation period) versus microseconds under CFS — about
   **4,388x** on one thread. PERIOD's whole design is to call `sched_yield()` at
   every key point to realise a chosen interleaving. Each controlled schedule
   in this environment therefore burns tens to hundreds of milliseconds just
   yielding, which is exactly what the "per schedule" column shows (48 ms to
   885 ms). On the paper's native Ubuntu 18.04 + Xeon host the same yield is far
   cheaper, which is why their slowdown stays in the 2–30x band.

2. **Different denominator.** The paper's Figure 7 reports "average execution
   speed during testing", measured with Pin instrumentation and normalised in a
   way that is specific to their harness. Our denominator is one native run of
   the ASAN-instrumented binary (1–5 microseconds). Dividing a schedule that
   includes dozens of 20 ms yields by a 2 microsecond baseline inevitably
   produces six-digit ratios. This is a valid *relative* measurement of our
   setup, but it is not the same statistic as the paper's.

3. **No cross-tool comparison.** Because Pin cannot run on kernel 6.18, we have
   no IPB/IDB/PCT numbers. The paper's central overhead claim — that PERIOD is
   *lower* than those tools — cannot be checked here in any form.

**Bottom line:** this experiment is an *environment-specific upper bound* on
PERIOD's overhead, consistent with the RQ3a micro-benchmark. It confirms the mechanism-level finding
that scheduler cost dominates on this kernel; it does not reproduce Figure 7.

## 5. What to say in Q&A

> "We ran the PERIOD arm of the overhead experiment on all ten CVE programs.
> The measured slowdown was very large — tens of thousands of times — because
> on WSL2 a single SCHED_DEADLINE yield costs about 20 milliseconds, which our
> RQ3a micro-benchmark isolated at roughly 4,400x over CFS. The paper's 2–30x
> figure comes from a native Ubuntu host and a different measurement harness.
> We could not run IPB, IDB or PCT because their Pin 2.12 instrumentation
> refuses any kernel above 3.x. So we treat this as a WSL2-specific upper bound,
> not a reproduction of Figure 7."

Chinese: 我们把开销实验的 PERIOD 这一臂在全部 10 个 CVE 上跑完了。测出来的减速非常大，几万倍，原因是 WSL2 上一次 SCHED_DEADLINE yield 就要约 20 毫秒，我们 RQ3a 的微基准已经把它单独量出来是 CFS 的约 4400 倍。论文那个 2–30 倍是原生 Ubuntu 主机、而且测法定义不一样。IPB/IDB/PCT 跑不了，因为它们的 Pin 2.12 拒绝 3.x 以上的内核。所以我们把这个当成 WSL2 环境下的上界，不当成 Fig.7 的复现。
