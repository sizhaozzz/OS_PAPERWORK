# RQ2 · Bug detection on three SCTBench programs

The local batch has **9 detections in 9 runs with measured outcomes**. Of the 63 planned run slots, 54 are unexecuted and 0 have tool errors. The comparison below uses the paper’s Table 2 as an external reference.

![Schedules to first bug](rq2_first_bug.svg)

## PERIOD replication

| Program | Detected | First bug, by repetition | First bug, mean ± SD | Paper first | Total schedules, mean ± SD | Paper total | Buggy schedules, mean ± SD | Paper buggy |
|---|---:|---|---:|---:|---:|---:|---:|---:|
| account | 3/3 | 10, 3, 6 | 6.33 ± 3.51 | 2 | 65 ± 0 | 65 | 26.67 ± 0.58 | 26 |
| bluetooth_driver | 3/3 | 9, 9, 9 | 9 ± 0 | 9 | 205 ± 0 | 205 | 7 ± 0 | 9 |
| circular_buffer | 3/3 | 17, 17, 17 | 17 ± 0 | 17 | 574 ± 48.5 | 871 | 58.67 ± 0.58 | 207 |

### What changed across runs

- **account** reached the bug 4.33 schedules later on average. Its mean total of 65 matched the paper.
- **bluetooth_driver** matched the published first-bug index. Its mean total of 205 matched the paper.
- **circular_buffer** matched the published first-bug index. Its mean total of 574 differed from the paper by -297 schedules.

## Six baseline methods

Each cell gives **local first-bug mean / published first-bug index**. A dash marks an unavailable index. Maple’s published cell gives the detection outcome and total schedules explored.

| Method | account | bluetooth_driver | circular_buffer |
|---|---:|---:|---:|
| IPB | — / 3 | — / 7 | — / 26 |
| IDB | — / 4 | — / 7 | — / 42 |
| DFS | — / 3 | — / 36 | — / 20 |
| PCT | — / 5 | — / 700 | — / 11 |
| Random | — / 8 | — / 8 | — / 1 |
| Maple | — / found, 80 total | — / not found, 57 total | — / not found, 58 total |

Validated local baseline runs: **0**. The published baseline values alone cannot establish a local cross-tool ranking.

## Reading the data

- One CSV row represents one planned local repetition. The paper fields repeat within a program–method pair and count as one reference observation. Empty fields represent unavailable measurements. A recorded zero detection requires an actual run.
- First bug is the 1-based schedule index of the first target failure. Total schedules cover the entire exploration. Buggy schedules count failing interleavings, including later failures. A first-bug mean uses detections with a known index. Error bars show sample SD (n − 1).
- The PERIOD batch used 3 repetitions per program, a 10,000-schedule limit and a 240-second timeout. The paper describes 10 invocations per program and a schedule budget of 10,000 in §4.1.3. No per-run variation is available from Table 2.
- The included compatibility log records a Pin startup failure on the analysis host. No benchmark ran in that check. Default Maple profiling and active testing use a different stopping rule from systematic exploration.

## Sources and regeneration

[Experiment CSV](rq2_results.csv) · [Local Pin check](evidence/runtime-check/batch.log) · [Benchmark compilation log](evidence/runtime-check/benchmark-build.log) · [Original PERIOD logs](../rq-rq2-20261126T190054Z-1/rq2/) · [Wen et al., Table 2](https://wcventure.github.io/pdf/ICSE2022_PERIOD.pdf#page=9)

Rebuild from the archived evidence with Python 3 and Matplotlib (tested with Matplotlib 3.10.8). To render an existing CSV, run only the second command.

```sh
python3 scripts/rq2_collect.py
python3 scripts/rq2_report.py results/rq2-comparison/rq2_results.csv
```

## Baseline execution and evidence

The [baseline script](../../scripts/run-rq2-baselines.sh) targets a legacy x86-64 Linux guest, with Python 2, GNU make, GCC/G++, protobuf 2.4.1 and the realtime permissions required by Maple. SCTBench uses its bundled Pin. The separate idiom Maple checkout requires a compatible Pin kit (revision 62732 or later). The guest run remains unverified.

Source revisions: [SCTBench d59ab26](https://github.com/mc-imperial/sctbench/tree/d59ab26ddaedcd575ffb6a1f5e9711f7d6d2d9f2) and [idiom Maple 14b2769](https://github.com/jieyu/maple/tree/14b2769a07473f9eca6ea1bc7f57bbefe1db46f4). Set the three paths below to the prepared checkouts and Pin kit. The output directory must be new.

```sh
SCT_ROOT=$HOME/sctbench IDIOM_MAPLE_ROOT=$HOME/maple IDIOM_PIN_HOME=$HOME/pin-idiom bash scripts/run-rq2-baselines.sh /vagrant/rq2-baselines-01
```

The driver builds the three benchmark binaries, records ten race profiles per program, then runs three repetitions per method. DFS, IPB, IDB, PCT and Random share a 10,000-execution ceiling and 240-second exploration budget per repetition. The IPB/IDB allowance includes repeated executions across bounds 0–3. PCT uses depth 3. PCT and Random use seeds 1, 2 and 3. Maple runs its default profiling and active stages under a 240-second limit; its schedule budget is unspecified.

The batch log and attempts.csv record setup, driver exit codes and raw log locations. Confirm the target assertion in a raw log before recording a detection. A controller failure, startup failure or missing log supplies no bug outcome. For bounded methods, document how repeats affect the chosen first-bug index before comparing with Table 2.

To incorporate a reviewed batch, copy its evidence under the repository. Supply a CSV with the first eleven columns of rq2_results.csv (program through local_source), including a repository-relative log path per observation. Run `python3 scripts/rq2_collect.py --reviewed reviewed.csv` followed by the plotting command above. Unexecuted slots remain empty.
