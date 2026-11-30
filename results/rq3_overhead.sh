#!/bin/bash
# PERIOD-only overhead measurement (replica of paper RQ3 / Fig.7, PERIOD arm only)
# Runs inside the pinned author container. Measures native execution time via the
# instrumentation's Dry_Run mode (shared memory si->time, nanoseconds), and PERIOD
# controlled execution time via run_PDS.py -o (overhead-testing mode).
set -u

BENCH=/workdir/PERIOD/evaluation/ConVul-CVE-Benchmarks
DBDS=/workdir/PERIOD/tool/DBDS
OUT=/workdir/PERIOD/rq3_results
mkdir -p "$OUT"

PROGS="CVE-2009-3547 CVE-2011-2183 CVE-2013-1792 CVE-2015-7550 CVE-2016-1972 CVE-2016-1973 CVE-2016-7911 CVE-2016-9806 CVE-2017-15265 CVE-2017-6346"

CSV="$OUT/overhead.csv"
echo "program,native_ns_median,keypoints_M,schedules,period_total_s,period_per_sched_us,slowdown,reps_native,reps_period" > "$CSV"

export PYTHONPATH="$DBDS:${PYTHONPATH:-}"
export ROOT_DIR=/workdir/PERIOD

for p in $PROGS; do
  d="$BENCH/$p"
  echo "===== $p ====="
  cd "$d" || continue

  bin=$(grep -oE -- '-o [^ ]+' build.sh | tail -1 | awk '{print $2}')
  if [ -z "$bin" ]; then echo "NO_BIN_NAME $p"; echo "$p,ERR_NO_BIN" >> "$CSV"; continue; fi

  if [ ! -x "$bin" ]; then
    echo "BUILD $p -> $bin"
    timeout 300 ./build.sh > "$OUT/build_$p.log" 2>&1
    if [ $? -ne 0 ] || [ ! -x "$bin" ]; then
      echo "BUILD_FAIL $p"; echo "$p,ERR_BUILD" >> "$CSV"; continue
    fi
  fi

  # native timing: 10 Dry_Run executions, read si->time from shared memory
  : > "$OUT/native_$p.txt"
  for i in $(seq 1 10); do
    ipcrm -M 1111 2>/dev/null
    ASAN_OPTIONS=abort_on_error=1:detect_leaks=0 TSAN_OPTIONS=report_bugs=0 \
      Dry_Run=1 DBDS_Run=0 NO_Trace=1 "./$bin" >/dev/null 2>&1
    /tmp/readshm 2>/dev/null | grep -oE 'TIME_NS=[0-9]+' | cut -d= -f2 >> "$OUT/native_$p.txt"
  done
  native_med=$(sort -n "$OUT/native_$p.txt" | awk '{a[NR]=$1} END{print a[int((NR+1)/2)]}')
  M=$(/tmp/readshm 2>/dev/null | grep -oE 'M=[0-9]+' | cut -d= -f2)
  [ -z "$native_med" ] && native_med=0
  [ -z "$M" ] && M=0
  rep_n=$(grep -c . "$OUT/native_$p.txt")

  # PERIOD controlled: overhead-testing mode, 3 reps, capture schedules and total time
  : > "$OUT/period_$p.txt"
  for r in 1 2 3; do
    ipcrm -M 1111 2>/dev/null
    timeout 180 python3 "$DBDS/run_PDS.py" -o -y -d 3 -f 200 "$d/$bin" > "$OUT/period_${p}_r$r.log" 2>&1
    sched=$(grep '^Round' "$OUT/period_${p}_r$r.log" | tail -1 | awk '{print $3}')
    tstr=$(grep '^Time' "$OUT/period_${p}_r$r.log" | tail -1 | awk '{print $3}')
    [ -z "$sched" ] && sched=0
    if [ -n "$tstr" ]; then
      tsec=$(echo "$tstr" | awk -F: '{print $1*3600+$2*60+$3}')
    else
      tsec=0
    fi
    echo "$sched $tsec" >> "$OUT/period_$p.txt"
  done
  rep_p=$(grep -c . "$OUT/period_$p.txt")
  avg_sched=$(awk '{s+=$1} END{print (NR?s/NR:0)}' "$OUT/period_$p.txt")
  avg_tsec=$(awk '{s+=$2} END{print (NR?s/NR:0)}' "$OUT/period_$p.txt")

  if [ "$native_med" -gt 0 ] && [ "$avg_sched" -gt 0 ] && [ "$avg_tsec" -gt 0 ]; then
    per_sched_us=$(awk -v t="$avg_tsec" -v n="$avg_sched" 'BEGIN{printf "%.2f", t*1000000/n}')
    slowdown=$(awk -v u="$per_sched_us" -v ns="$native_med" 'BEGIN{printf "%.1f", u*1000/ns}')
  else
    per_sched_us=0; slowdown=0
  fi

  echo "$p,$native_med,$M,$avg_sched,$avg_tsec,$per_sched_us,$slowdown,$rep_n,$rep_p" >> "$CSV"
  echo "RESULT $p native_ns=$native_med M=$M sched=$avg_sched t_s=$avg_tsec slowdown=$slowdown"
done

echo "===== DONE ====="
cat "$CSV"
