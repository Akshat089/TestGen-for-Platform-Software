#!/usr/bin/env bash
# ENASE extra evaluation, Part B: a jqwik ActionChain baseline in the same-oracle setting (fair/README.md, RUNS.md).
# Uses the work fair.sh left in $MUT_WORK/fair (monitors, planted mutants, fixed/buggy classes); changes none of it.
# New results only: fair/jqwik.<key>.fair.rows.tsv, fair/jqwik.validity.tsv, fair/jqwik.bugs.tsv, fair/jqwik.gen.tsv.
#   fair/jqwik.sh gen      [bugs]   # generate: 10 seeds per bug version (fixed), budget = TestGen's time for all strings
#   fair/jqwik.sh classes  [keys]   # the 7 classes' mutants (FairDriver, mode=mutants)
#   fair/jqwik.sh bugs     [bugs]   # the 12 real bugs (FairDriver, mode=bug)
#   fair/jqwik.sh collect
# jqwik 1.7.4 (jqwik-api, jqwik-engine) and JUnit Platform 1.9.2 jars are expected in $MUT_WORK/fair/jqwik/lib.
set -uo pipefail
HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"; D4J_DIR="$(cd "$HERE/.." && pwd)"; TG="$(cd "$D4J_DIR/../.." && pwd)"
MUT_WORK="${MUT_WORK:-$HOME/.cache/testgen-d4j-mutation}"; FW="$MUT_WORK/fair"; JW="$FW/jqwik"
SEEDS="${SEEDS:-1 2 3 4 5 6 7 8 9 10}"; GEN_JOBS="${GEN_JOBS:-4}"; THREADS="${THREADS:-12}"; TIMEOUT="${TIMEOUT:-30}"
export JAVA_HOME="${JAVA11_HOME:-/usr/lib/jvm/java-11-openjdk-amd64}" PATH="${JAVA11_HOME:-/usr/lib/jvm/java-11-openjdk-amd64}/bin:$PATH"
export TZ="America/Los_Angeles"
PL="$TG/pl-platform-testing/target/classes"; GM="$TG/genatc-mutation/target/classes"
JUNIT=$(find "$HOME/.m2/repository/junit" -name 'junit-4.13.1.jar' | head -1)
HAMCREST=$(find "$HOME/.m2/repository/org/hamcrest" -name 'hamcrest-core-1.3.jar' | head -1)
JQ=$(ls "$JW"/lib/*.jar | tr '\n' ':')
PKG="in.ac.iiitb.plproject.atc.generated"
B="$JW/build"; mkdir -p "$B/fairmon" "$B/tools"
javac -nowarn -d "$B/fairmon" -cp "$JUNIT" "$HERE"/src/fairmon/*.java || exit 1
javac -nowarn -d "$B/tools" -cp "$PL:$GM:$B/fairmon:$JUNIT:$JQ" "$HERE"/src/in/ac/iiitb/plproject/fair/*.java \
  "$HERE"/src-jqwik/in/ac/iiitb/plproject/fair/*.java || exit 1
TOOLS_CP="$B/tools:$B/fairmon:$PL:$GM:$JUNIT:$HAMCREST:$JQ"
classes=( "setuniquelist Collections-19" "setuniquelist4 Collections-21" "flat3map Collections-6" "multivaluemap Collections-4"
          "treelist Collections-20" "listorderedmap4 Collections-22" "strbuilder Lang-59" )
spec_of_bug() { case "$1" in Collections-1|Collections-6) echo Flat3Map;; Collections-5|Collections-15|Collections-16|Collections-19) echo SetUniqueList;;
  Collections-21) echo SetUniqueList4;; Collections-22) echo ListOrderedMap4;; Collections-20) echo TreeList;; Collections-4) echo MultiValueMap;;
  Lang-59|Lang-61) echo StrBuilder;; esac; }
ALLBUGS=$(tail -n +2 "$D4J_DIR/bugs.csv" | cut -d, -f1 | tr '\n' ' ')
cmd="${1:-}"; shift || true

common() { grep -E '^(runtimeCp|mutationCp|fairmonCp)=' "$1"; echo "threads=$THREADS"; echo "timeoutSeconds=$TIMEOUT"
  echo "checkTools=testgen-long,testgen-all,testgen-family"; echo "allowNativeFalseAlarms=false"; }

case "$cmd" in
gen)
  for bug in ${*:-$ALLBUGS}; do
    BW="$FW/bugs/$bug"; spec=$(spec_of_bug "$bug")
    # TestGen's time for all strings of this version (timing.tsv, run 1, total_ms), as for RandPre-timed
    budget=$(awk -F'\t' -v b="$bug" '$1==b && $6=="1"{s+=$11} END{print s+0}' "$HERE/timing.tsv")
    for seed in $SEEDS; do
      while (( $(jobs -rp | wc -l) >= GEN_JOBS )); do wait -n; done
      ( G="$FW/gen/$bug/jqwik-s$seed"; [[ -f "$G/.done" ]] && exit 0; rm -rf "$G"; mkdir -p "$G"
        ( cd "$G" && timeout 3600 java -Xmx768m -cp "$BW/monitor-f:$BW/fixed-classes:$TOOLS_CP" in.ac.iiitb.plproject.fair.JqwikGen \
            spec="$D4J_DIR/specs/$spec.spec" contracts="$BW/monitor-src/contracts.tsv" \
            monitorHelper="$BW/monitor-src/${PKG//.//}/Helper.java" seed="$seed" budgetMs="$budget" out="$G" ) > "$G/gen.log" 2>&1 \
          && touch "$G/.done" || echo "GENFAIL jqwik $bug s$seed: $G/gen.log"
        echo "jqwik $bug s$seed: $(tail -n +2 "$G/jqwik.tsv" 2>/dev/null | head -1)" ) &
    done
  done; wait ;;
classes)
  for row in "${classes[@]}"; do read -r key bug <<< "$row"
    [[ -n "${*:-}" && " $* " != *" $key "* ]] && continue
    K="$FW/classes/$key"; JK="$JW/classes/$key"; mkdir -p "$JK"
    sample="$D4J_DIR/mutation/$key.status.tsv"; [[ -f "$HERE/$key.status.tsv" ]] && sample="$HERE/$key.status.tsv"
    a=$(awk -F'\t' '$3=="yes"{print $1"\t"$2}' "$sample" | sort); b=$(awk -F'\t' '$3=="yes"{print $1"\t"$2}' "$K/plant-out/$key.status.tsv" | sort)
    [[ "$a" == "$b" ]] || { echo "jqwik.sh: $key: planted sample differs from $sample" >&2; continue; }
    : > "$JK/suites.tsv"
    for seed in $SEEDS; do printf 'jqwik\tjqwik-s%s\t%s\n' "$seed" "$FW/gen/$bug/jqwik-s$seed/src" >> "$JK/suites.tsv"; done
    { echo "mode=mutants"; echo "scope=$key"; echo "suites=$JK/suites.tsv"; echo "monitor=$K/monitor"; echo "orig=$K/plant/orig"
      echo "mutantsDir=$K/plant/mutants"; echo "sample=$sample"; echo "projectClasses=$FW/bugs/$bug/fixed-classes"
      echo "validity=$JK/validity.tsv"; echo "rows=$HERE/jqwik.$key.fair.rows.tsv"; echo "work=$JK/run"; common "$K/fair.properties"; } > "$JK/fair.properties"
    echo "== jqwik mutants $key"
    java -cp "$TOOLS_CP" in.ac.iiitb.plproject.fair.FairDriver "$JK/fair.properties" > "$JK/driver.log" 2>&1
    echo "   rc $? ($(tail -1 "$JK/driver.log"))"
  done ;;
bugs)
  for bug in ${*:-$ALLBUGS}; do
    BW="$FW/bugs/$bug"; JB="$JW/bugs/$bug"; mkdir -p "$JB"; : > "$JB/suites.tsv"
    for seed in $SEEDS; do printf 'jqwik\tjqwik-s%s\t%s\n' "$seed" "$FW/gen/$bug/jqwik-s$seed/src" >> "$JB/suites.tsv"; done
    { echo "mode=bug"; echo "scope=$bug"; echo "suites=$JB/suites.tsv"; echo "monitor=$BW/monitor-f"; echo "projectClasses=$BW/fixed-classes"
      echo "buggyMonitor=$BW/monitor-b"; echo "buggyClasses=$BW/buggy-classes"; echo "validity=$JB/validity.tsv"
      echo "rows=$JB/bug.rows.tsv"; echo "work=$JB/run"; common "$BW/fair.properties"; } > "$JB/fair.properties"
    rm -f "$JB/bug.rows.tsv"
    echo "== jqwik bug $bug"
    java -cp "$TOOLS_CP" in.ac.iiitb.plproject.fair.FairDriver "$JB/fair.properties" > "$JB/driver.log" 2>&1
    echo "   rc $? ($(tail -1 "$JB/driver.log"))"
  done ;;
collect)
  { printf 'scope\ttool\tsuite\tstatus\ttests\tinvalid_first_call\tpct_invalid\tinvalid_any_call\tno_call\tfalse_alarms\tflaky\tnot_run\tnot_fresh\tkept\tcalls_median\tcalls_max\tassertions_removed\toffapi_markers\tcalls_by_op\treason\n'
    cat "$JW"/classes/*/validity.tsv "$JW"/bugs/*/validity.tsv 2>/dev/null; } > "$HERE/jqwik.validity.tsv"
  { printf 'bug\ttool\tsuite\ttests\tkept\tresult\ttest\tcall\tmessage\n'; for f in "$JW"/bugs/*/bug.rows.tsv; do tail -n +2 "$f"; done; } > "$HERE/jqwik.bugs.tsv"
  { printf 'bug\tsuite\tseed\tbudget_ms\tms\ttries\ttries_run\ttests\tcalls\tskipped_pre\tthrew\tdisagree\tthrew_by\tjqwik_failures\n'
    for f in "$FW"/gen/*/jqwik-s*/jqwik.tsv; do b=$(basename "$(dirname "$(dirname "$f")")"); s=$(basename "$(dirname "$f")")
      tail -n +2 "$f" | sed "s|^|$b\t$s\t|"; done; } > "$HERE/jqwik.gen.tsv"
  echo "collected" ;;
*) sed -n 2,9p "$0"; exit 64 ;;
esac
