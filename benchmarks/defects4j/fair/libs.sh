#!/usr/bin/env bash
# ENASE extra evaluation, Part A: TestGen vs RandPre / RandPre-pool on the 14 libraries (see RUNS.md).
# Nothing in TestGen, the specs, the adapters, the test strings or the mutants is changed. Scratch: $MUT_WORK/fair/libs.
#   fair/libs.sh strings                 # short (git d697f30^), long (specs/), family (operator-suites/teststrings) per library
#   fair/libs.sh testgen [keys]          # TestGen per string (LibEval) -> $LW/<key>/testgen-<set>/{rows.tsv,src}
#   fair/libs.sh monitor [keys]          # MonitorGen on the library's own Helper.java (contracts.tsv for RandPre)
#   fair/libs.sh randpre [keys]          # RandPre, RandPre-pool: 1000 draws/call, seeds 1..10
#   fair/libs.sh randpre-timed [keys]    # the same with TestGen's time per string (from the testgen rows)
#   fair/libs.sh score [keys]            # every suite against the hand-written and generated mutants (LibMut)
set -uo pipefail
HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"; D4J_DIR="$(cd "$HERE/.." && pwd)"; TG="$(cd "$D4J_DIR/../.." && pwd)"
MUT_WORK="${MUT_WORK:-$HOME/.cache/testgen-d4j-mutation}"; FW="$MUT_WORK/fair"; LW="$FW/libs"
JOBS="${JOBS:-8}"; SEEDS="${SEEDS:-1 2 3 4 5 6 7 8 9 10}"
export JAVA_HOME="${JAVA11_HOME:-/usr/lib/jvm/java-11-openjdk-amd64}" PATH="${JAVA11_HOME:-/usr/lib/jvm/java-11-openjdk-amd64}/bin:$PATH"
export TZ="America/Los_Angeles"
SPF_HOME_DIR="${GENATC_SPF_HOME:-$HOME/.genatc-spf}"
export LD_LIBRARY_PATH="$SPF_HOME_DIR/jpf-symbc/lib${LD_LIBRARY_PATH:+:$LD_LIBRARY_PATH}"
PL="$TG/pl-platform-testing/target/classes"; GM="$TG/genatc-mutation/target/classes"
JUNIT=$(find "$HOME/.m2/repository/junit" -name 'junit-4.13.1.jar' | head -1)
HAMCREST=$(find "$HOME/.m2/repository/org/hamcrest" -name 'hamcrest-core-1.3.jar' | head -1)
PKG="in.ac.iiitb.plproject.atc.generated"
B="$LW/build"; mkdir -p "$B/fairmon" "$B/tools"
javac -nowarn -d "$B/fairmon" -cp "$JUNIT" "$HERE"/src/fairmon/*.java || exit 1
javac -nowarn -d "$B/tools" -cp "$PL:$GM:$B/fairmon:$JUNIT" "$HERE"/src/in/ac/iiitb/plproject/fair/*.java \
  "$HERE"/src/in/ac/iiitb/plproject/atc/*.java || exit 1
TOOLS_CP="$B/tools:$B/fairmon:$PL:$GM:$JUNIT:$HAMCREST"
ALL="stack queue mathlib arraylib linkedlist heap set hashmap bst graph lrucache taskqueue ticketservice orderservice"
spec_of() { case "$1" in stack) echo Stack;; queue) echo Queue;; mathlib) echo MathLib;; arraylib) echo IntArray;;
  linkedlist) echo LinkedList;; heap) echo MinHeap;; set) echo StringSet;; hashmap) echo HashMapLib;; bst) echo BinarySearchTree;;
  graph) echo Graph;; lrucache) echo LruCache;; taskqueue) echo TaskQueue;; ticketservice) echo TicketService;; orderservice) echo OrderService;; esac; }
cmd="${1:-}"; shift || true; KEYS="${*:-$ALL}"
throttle() { while (( $(jobs -rp | wc -l) >= JOBS )); do wait -n; done; }

case "$cmd" in
strings)
  for k in $KEYS; do s=$(spec_of "$k"); d="$LW/$k/strings"; mkdir -p "$d"
    git -C "$TG" show "d697f30^:specs/$s.tests" > "$d/short.tests"
    cp "$TG/specs/$s.tests" "$d/long.tests"
    # the family as committed with its results (f38b36b); stack and queue were later deleted from the working tree
    for f in $(git -C "$TG" ls-tree --name-only f38b36b "genatc-mutation/operator-suites/teststrings/$k/" | sort); do
      git -C "$TG" show "f38b36b:$f"; echo; done > "$d/family.tests"
    echo "$k: short $(grep -c '^test ' "$d/short.tests") long $(grep -c '^test ' "$d/long.tests") family $(grep -c '^test ' "$d/family.tests")"
  done ;;
testgen)
  for k in $KEYS; do for set in short long family; do throttle
    ( o="$LW/$k/testgen-$set"; [[ -f "$o/.done" ]] && exit 0; rm -rf "$o"; mkdir -p "$o"
      cd "$TG/pl-platform-testing" && java -cp "$TOOLS_CP" in.ac.iiitb.plproject.atc.LibEval "$k" "$set" "$LW/$k/strings/$set.tests" "$o" \
        > "$o/log.txt" 2>&1
      grep '^ROW' "$o/log.txt" | cut -f2- > "$o/rows.tsv"; touch "$o/.done"; echo "testgen $k $set: $(wc -l < "$o/rows.tsv") rows" ) &
  done; done; wait ;;
monitor)
  for k in $KEYS; do s=$(spec_of "$k"); M="$LW/$k/monitor"; rm -rf "$M"; mkdir -p "$M/other" "$M/classes"
    others=(); for f in "$TG/libraries/$k"/*.java; do [[ "$(basename "$f")" != Helper.java ]] && others+=("$f"); done
    # the library's other classes (orderservice) go on the classpath beside the monitored Helper
    if (( ${#others[@]} )); then javac -nowarn -d "$M/other" -sourcepath "$TG/libraries/$k" "${others[@]}" || exit 1; fi
    java -cp "$TOOLS_CP" in.ac.iiitb.plproject.fair.MonitorGen "$TG/specs/$s.spec" "$TG/libraries/$k/Helper.java" "$M/other" "$M/src" || exit 1
    javac -nowarn -d "$M/classes" -cp "$M/other:$B/fairmon" "$M"/src/${PKG//.//}/*.java || exit 1
    echo "monitor $k ok"
  done ;;
randpre|randpre-timed)
  for k in $KEYS; do s=$(spec_of "$k"); M="$LW/$k/monitor"
    if [[ "$cmd" == randpre-timed ]]; then   # TestGen's own time per string (LibEval total_ms), as RandPre's timing= file
      { printf 'scope\tstring\trun\ttotal_ms\n'
        for set in short long family; do [[ -f "$LW/$k/testgen-$set/.done" ]] && awk -F'\t' -v sc="$k-$set" '{print sc"\t"$4"\t1\t"$10}' "$LW/$k/testgen-$set/rows.tsv"; done
      } > "$LW/$k/timing.tsv"; fi
    for set in ${SETS:-short long family}; do for pool in false true; do for seed in $SEEDS; do throttle
      tool=randpre; [[ $pool == true ]] && tool=randpre-pool; [[ "$cmd" == randpre-timed ]] && tool="$tool-timed"
      ( o="$LW/$k/$tool-$set-s$seed"; [[ -f "$o/.done" ]] && exit 0; rm -rf "$o"; mkdir -p "$o"
        if [[ "$cmd" == randpre-timed ]]; then budget=(timing="$LW/$k/timing.tsv" scope="$k-$set"); else budget=(draws=1000); fi
        ( cd "$TG/pl-platform-testing" && timeout 36000 java -Xmx512m -cp "$M/classes:$M/other:$B/fairmon:$TOOLS_CP" \
            in.ac.iiitb.plproject.fair.RandPre spec="$TG/specs/$s.spec" tests="$LW/$k/strings/$set.tests" which=all \
            seed="$seed" pool="$pool" "${budget[@]}" contracts="$M/src/contracts.tsv" \
            monitorHelper="$M/src/${PKG//.//}/Helper.java" out="$o" ) > "$o/gen.log" 2>&1 || { echo "FAIL $tool $k $set s$seed: $o/gen.log"; exit 1; }
        touch "$o/.done" ) &
    done; done; done
  done; wait ;;
score)
  for k in $KEYS; do
    java -Xmx1g -cp "$TOOLS_CP" in.ac.iiitb.plproject.fair.LibMut "$k" "$LW/$k" "$TG/libraries/$k" "$TG/genatc-mutation/mutations/$k.mutants" \
      "$TG/genatc-mutation/operator-suites/$k.mutants" "${THREADS:-12}" "$JUNIT:$HAMCREST" "$JUNIT:$HAMCREST:$B/fairmon" > "$LW/$k/score.log" 2>&1
    echo "score $k: rc $? $(tail -1 "$LW/$k/score.log")"
  done ;;
*) sed -n 2,9p "$0"; exit 64 ;;
esac
