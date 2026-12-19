#!/usr/bin/env bash
# ENASE extra evaluation, Part D: where TestGen's generation time goes (see RUNS.md and REPORT.md section 15.D).
# TestGen is not changed and no timing line is added to it. Two runs of the same strings through FairTiming
# (which only calls GenatcMain.generate):
#   plain: no instrumentation. Per genCTC round, file timestamps that TestGen's SPF engine already leaves in
#          spf-work/round<k>/: the driver source (src/), its compiled classes (classes/), run.jpf (written just
#          before the SPF process starts) and spf-console.log (written by the SPF process until it ends).
#   jfr:   the same, with JDK Flight Recorder in every JVM (JAVA_TOOL_OPTIONS; each SPF process inherits it), used
#          only for the split inside the SPF process (start-up / JPF execution / constraint encoding / solving).
# Strings: the 14 long strings and their prefixes of 4, 8, 12, 16, 20, 24 calls (as --depth-timing), plus
# collection-size strings (bst, taskqueue) written to scratch only. Scratch: $MUT_WORK/fair/partD. Run it alone.
#   fair/partD.sh plain|jfr [libs]
set -uo pipefail
HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"; D4J_DIR="$(cd "$HERE/.." && pwd)"; TG="$(cd "$D4J_DIR/../.." && pwd)"
MUT_WORK="${MUT_WORK:-$HOME/.cache/testgen-d4j-mutation}"; X="$MUT_WORK/fair/partD"
J11="${JAVA11_HOME:-/usr/lib/jvm/java-11-openjdk-amd64}"; export JAVA_HOME="$J11" PATH="$J11/bin:$PATH" TZ="America/Los_Angeles"
export LD_LIBRARY_PATH="${GENATC_SPF_HOME:-$HOME/.genatc-spf}/jpf-symbc/lib${LD_LIBRARY_PATH:+:$LD_LIBRARY_PATH}"
JUNIT=$(find "$HOME/.m2/repository/junit" -name 'junit-4.13.1.jar' | head -1)
B="$MUT_WORK/fair/libs/build"   # LibEval/FairTiming tools, built by fair/libs.sh
CP="$B/tools:$B/fairmon:$TG/pl-platform-testing/target/classes:$TG/genatc-mutation/target/classes:$JUNIT"
mode="${1:?plain or jfr}"; shift
ALL="stack queue mathlib arraylib linkedlist heap set hashmap bst graph lrucache taskqueue ticketservice orderservice"
# LibraryRegistry resolves specs/ and libraries/ against "..": run from a folder whose parent links to them
mkdir -p "$X/root"; ln -sfn "$TG/specs" "$X/root/specs"; ln -sfn "$TG/libraries" "$X/root/libraries"
jfropt="-XX:StartFlightRecording=settings=profile,dumponexit=true -XX:FlightRecorderOptions=stackdepth=2048"
run_in() {   # $1 cwd (JFR files land there), rest: FairTiming args
  local cwd="$1"; shift; rm -rf "$cwd"; mkdir -p "$cwd"
  if [[ "$mode" == jfr ]]; then
    ( cd "$cwd" && JAVA_TOOL_OPTIONS="$jfropt" java -cp "$CP" in.ac.iiitb.plproject.atc.FairTiming "$@" )
  else
    ( cd "$cwd" && java -cp "$CP" in.ac.iiitb.plproject.atc.FairTiming "$@" )
  fi
}
out="$X/$mode.rows.tsv"; [[ -f "$out" ]] || printf 'library\tstring\tcalls\trun\tstatus\trounds\tspf_runs\tspf_ms\ttotal_ms\twall_ms\tdetail\n' > "$out"
for k in ${*:-$ALL}; do
  echo "== $mode depth $k"
  run_in "$X/root/w-$mode-$k" lib "$k" "$X/$mode/depth" "$mode" 4 8 12 16 20 24 > "$X/$mode-depth-$k.log" 2>&1
  grep '^ROW' "$X/$mode-depth-$k.log" | cut -f2- | tee -a "$out"
done
# collection size: a measured membership call after N elements, N = 5, 20, 50 (strings written to scratch only)
if [[ -z "${*:-}" || " $* " == *" collections "* ]]; then
  mkdir -p "$X/strings"
  for n in 5 20 50; do
    { printf 'test BstSize%s {\n    sequence: ' "$n"
      for ((i = 0; i < n; i++)); do printf 'insert -> '; done
      for ((i = n; i < 50; i++)); do printf 'contains -> '; done
      printf 'delete;\n}\n'; } > "$X/strings/bst-$n.tests"
    { printf 'test TaskQueueSize%s {\n    sequence: ' "$n"
      for ((i = 0; i < n; i++)); do printf 'submit -> '; done
      printf 'getResult -> cancelTask;\n}\n'; } > "$X/strings/taskqueue-$n.tests"
  done
  for lib in bst taskqueue; do
    ls "$TG/libraries/$lib"/*.java > "$X/strings/$lib.sources"
    spec=BinarySearchTree; [[ $lib == taskqueue ]] && spec=TaskQueue
    for n in 5 20 50; do
      echo "== $mode collection $lib $n"
      run_in "$X/root/w-$mode-$lib-$n" d4j "$lib-$n" "$TG/specs/$spec.spec" "$X/strings/$lib-$n.tests" "$X/strings/$lib.sources" \
        "$X/$mode/coll" "$mode" > "$X/$mode-coll-$lib-$n.log" 2>&1
      grep '^ROW' "$X/$mode-coll-$lib-$n.log" | cut -f2- | tee -a "$out"
    done
  done
fi
