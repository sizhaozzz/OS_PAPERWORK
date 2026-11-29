#!/usr/bin/env bash
# Run inside the SCTBench Linux guest. No downloads or system modifications.
# Usage: bash run-rq2-baselines.sh /absolute/path/to/new-batch
set -eu
export LC_ALL=C PYTHONUNBUFFERED=1
src=$(readlink -f "${SCT_ROOT:-$HOME/sctbench}")
maple=$(readlink -m "${IDIOM_MAPLE_ROOT:-$HOME/maple}")
out=$(readlink -m "${1:?Supply a new output directory}")
mkdir -p "$(dirname "$out")"
mkdir "$out" # Never mix attempts or overwrite logs.
exec > >(tee "$out/batch.log") 2>&1
uname -srm
echo "SCTBench=$src  idiom Maple=$maple  SCTBench schedule cap=10000 per repetition  exploration seconds=240  reps=3"
export PROTOBUF_HOME=${PROTOBUF_HOME:-/usr}
export PIN_HOME="$src/pin" MAPLE_HOME="$src/maple" cluster=0
export PATH="$MAPLE_HOME/script:$src/scripts:$PATH"
echo "Checking the pinned Pin before any workload"
"$PIN_HOME/pin.sh" -version || exit 2
for checkout in "$src" "$maple"; do
    if [ -d "$checkout/.git" ]; then (cd "$checkout" && git rev-parse HEAD); fi
done
python -c 'import sys; assert sys.version_info.major == 2; import google.protobuf'
for f in make g++ gcc protoc; do command -v "$f"; done
# A new suite tree gives each batch its own race databases.
work=$(mktemp -d)
export ROOT="$work"
suite=concurrent-software-benchmarks
mkdir -p "$ROOT/benchmarks/$suite"
ln -s "$src/maple" "$ROOT/maple"
ln -s "$src/scripts" "$ROOT/scripts"
ln -s "$src/pin" "$ROOT/pin"
cd "$src/benchmarks/$suite"
cp common.inc run.py run.sh "$ROOT/benchmarks/$suite/"
build_maple
for program in account bluetooth_driver circular_buffer; do
    name=${program}_bad
    base="$ROOT/benchmarks/$suite"
    cp "$name.c" "$base/"
    mkdir -p "$base/obj/$name/run"
    gcc -O0 -g -pthread -o "$base/obj/$name/run/$name.x" "$base/$name.c"
    sha256sum "$base/$name.c" "$base/obj/$name/run/$name.x"
done
printf 'program,method,rep,exit_code,log_directory\n' > "$out/attempts.csv"
single="$src/scripts/run_single.py"
for program in account bluetooth_driver circular_buffer; do
    name=${program}_bad
    read -r threads steps < <(awk -v n="$name" '$2==n {print $3,$4}' "$src/benchmarks/buggy.txt")
    dest="$out/$program/profile"
    mkdir -p "$dest"
    "$single" "$suite" "$name" "$dest" 240 2 "$threads" "$steps" 0 10 10000 0 0 race > "$dest/driver.log" 2>&1
    db="$base/obj/$name/run_race"
    test -s "$db/race.db" && test -s "$db/sinfo.db" || { echo "Missing race profile for $name"; exit 3; }
    cp -a "$db" "$dest/"
    for method in DFS IPB IDB PCT Random; do
        case "$method" in
            DFS) mode=dfs; low=0; high=0 ;;
            IPB) mode=pb; low=0; high=4 ;;
            IDB) mode=db; low=0; high=4 ;;
            PCT) mode=pct; low=3; high=3 ;;
            Random) mode=random; low=0; high=0 ;;
        esac
        for rep in 1 2 3; do
            rel="$program/$method/rep$rep"
            mkdir -p "$out/$rel"
            rc=0
            # The upstream driver restarts its schedule counter at each bound.
            # Charge all completed executions (including revisits) to one run budget.
            (
                remaining=10000
                deadline=$((SECONDS + 240))
                prev=-1
                for ((step=low; step<=low || step<high; step++)); do
                    seconds=$((deadline - SECONDS))
                    ((seconds > 0)) || exit 124
                    slice="$out/$rel/bound-$step"
                    mkdir "$slice"
                    "$single" "$suite" "$name" "$slice" "$seconds" 2 "$threads" "$steps" "$step" "$((step+1))" "$remaining" "$rep" 0 "$mode" || exit $?
                    files=("$slice"/*.txt)
                    [[ -f "${files[0]}" ]] || exit 5
                    count=$(awk '/^finished execution [0-9]+$/ { n=$3 } END { print n+0 }' "${files[0]}")
                    echo "bound=$step completed=$count allowance=$remaining"
                    ((SECONDS < deadline)) || exit 124
                    ((count > 0)) || exit 5
                    remaining=$((remaining-count))
                    ((remaining > 0 && count != prev)) || break
                    prev=$count
                done
            ) > "$out/$rel/driver.log" 2>&1 || rc=$?
            echo "$program,$method,$rep,$rc,$rel" >> "$out/attempts.csv"
        done
    done
done
# Upstream idiom profiler / active scheduler is separate from SCTBench's Maple fork.
# Original Maple documents Pin revision 62732 or later and protobuf 2.4.1.
export PIN_HOME=${IDIOM_PIN_HOME:?Set IDIOM_PIN_HOME to the original Maple compatible Pin kit}
"$PIN_HOME/pin" -version || exit 4
test -x "$maple/maple" || { echo "Maple idiom checkout missing: $maple"; exit 4; }
make -C "$maple" compiletype=release
for program in account bluetooth_driver circular_buffer; do
    for rep in 1 2 3; do
        rel="$program/Maple/rep$rep"
        mkdir -p "$out/$rel"
        rc=0
        (cd "$out/$rel" && timeout -k 3 240 "$maple/maple" --- "$base/obj/${program}_bad/run/${program}_bad.x") > "$out/$rel/driver.log" 2>&1 || rc=$?
        echo "$program,Maple,$rep,$rc,$rel" >> "$out/attempts.csv"
    done
done
echo "Raw attempts recorded. Check target assertions, tool errors and cutoff before including measurements."
