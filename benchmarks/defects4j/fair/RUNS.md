# Runs for the ENASE extra evaluations (Parts A–D)

Every command that produced a number in `REPORT.md` section 15 (appended by `enase.py`). All commands run from
`benchmarks/defects4j`, on the machine in `README.md` ("Reproducing"), in the order given. Scratch: `$MUT_WORK/fair`
(default `~/.cache/testgen-d4j-mutation/fair`). Nothing in TestGen (`pl-platform-testing`, `genatc-mutation`), the
specs, the adapters, the test strings or the mutant files was changed. TestGen was used as already built
(`pl-platform-testing/target/classes`, `genatc-mutation/target/classes`); it was not rebuilt.

Seeds: 1–10 for every seeded tool (RandPre's own seeding: `Random(seed * 1000003 + string name hash)`).

New files (code): `libs.sh`, `partD.sh`, `jqwik.sh`, `enase.py`, `src/fairmon/LibMutMain.java`,
`src/in/ac/iiitb/plproject/atc/LibEval.java`, `src/in/ac/iiitb/plproject/fair/LibMut.java`,
`src-jqwik/in/ac/iiitb/plproject/fair/JqwikGen.java` (Part B, not run).
New files (results): `enase.md`, `enase.A*.tsv`, `enase.C*.tsv`, `../../../depth_breakdown.tsv`, `RUNS.md`.

## Part A: TestGen, RandPre and RandPre-pool on the 14 libraries

```bash
./fair/libs.sh strings
#   short  = git show d697f30^:specs/<Lib>.tests  (the checked-in strings the mutation experiments used)
#   long   = specs/<Lib>.tests                     (24 calls; ticketservice 23)
#   family = git show f38b36b:genatc-mutation/operator-suites/teststrings/<key>/<key>-NNN.tests (260 per library;
#            the commit that produced paper_mutation.md part 9; stack and queue were later deleted from the tree)
./fair/libs.sh testgen stack                                     # smoke test, then:
JOBS=6 setsid nohup ./fair/libs.sh testgen mathlib arraylib ticketservice orderservice hashmap set queue \
    linkedlist heap bst graph lrucache taskqueue > $MUT_WORK/fair/libs/logs/testgen.log 2>&1 < /dev/null &
./fair/libs.sh monitor                                           # MonitorGen on libraries/<key>/Helper.java + specs/<Lib>.spec
JOBS=4 SEEDS=1 ./fair/libs.sh randpre stack                      # smoke test, then:
JOBS=4 setsid nohup ./fair/libs.sh randpre > $MUT_WORK/fair/libs/logs/randpre.log 2>&1 < /dev/null &
THREADS=4 ./fair/libs.sh score stack                             # smoke test of the scorer
JOBS=3 SETS="short long" setsid nohup ./fair/libs.sh randpre-timed stack mathlib arraylib ticketservice \
    orderservice hashmap set > $MUT_WORK/fair/libs/logs/randpre-timed-1.log 2>&1 < /dev/null &
```

Then (after all TestGen rows existed; first per library through a waiting loop with `JOBS=4`, which was stopped and
replaced by one run with more parallelism; unfinished runs have no `.done` and are redone from scratch):

```bash
JOBS=12 setsid nohup ./fair/libs.sh randpre-timed > $MUT_WORK/fair/libs/logs/randpre-timed-3.log 2>&1 < /dev/null &
# each library, once its 120 RandPre suites exist, at low priority so the timed runs keep their CPU:
THREADS=3 nice -n 19 ./fair/libs.sh score <key>        # (looped over the 14 libraries)
```

- `libs.sh testgen` runs `LibEval <key> <set> <strings> <out>` (cwd `pl-platform-testing`): each string alone,
  through `LibraryRegistry.variantOf` and `GenatcMain.generate`, TestGen's SPF defaults (depth 300, 60 s per round,
  integers in [-1000, 1000]). Rows: `$MUT_WORK/fair/libs/<key>/testgen-<set>/rows.tsv`.
- `libs.sh randpre` / `randpre-timed` run the existing `RandPre` unchanged: `spec=specs/<Lib>.spec
  tests=<strings> which=all seed=<s> pool=false|true` and `draws=1000`, or `timing=<key>/timing.tsv scope=<key>-<set>`
  where `timing.tsv` holds TestGen's `total_ms` for each string from the `testgen` rows above (this run, not a
  separate timing run; the TestGen run shared the machine with other jobs, load average up to about 22 on 16
  threads, so these budgets are generous to RandPre). The monitor for its precondition check:
  `libs.sh monitor` (MonitorGen; orderservice's Catalogue/Ledger/Audit compiled beside it).
- `libs.sh score <key>` runs `LibMut`: every suite (testgen-short/long/family; randpre*-<set>-s<seed>) compiled
  once against the correct library, each test method run twice on it (a method failing either time is dropped:
  `score/baseline.tsv`, `score/fail-on-correct.tsv`), then every mutant of `genatc-mutation/mutations/<key>.mutants`
  and `genatc-mutation/operator-suites/<key>.mutants` planted with `Mutant.applyTo`, compiled, and run in a child
  JVM (`fairmon.LibMutMain`, -Xmx256m, watchdog 90 s, restarted after the suite that hung). Kill rule of
  `MutationRunner`: a failing PRE/POST assertion, an exception or a timeout (JUnit's 2 s per test, or the
  watchdog). 12 threads.

Check against the existing results: TestGen's short string on stack's generated mutants gives 37 killed,
11 survived, 3 invalid (`genatc-mutation/operator-suites/SUMMARY.txt`: 37, 11, 3); stack's family has 24 TestGen tests
failing on the correct library (`results/stack.teststrings.tsv`: 24 failed).

## Part B: jqwik — not run

jqwik is not in the local Maven repository (`~/.m2/repository/net/jqwik` absent), so it cannot be added to the build
offline. jqwik 1.7.4 jars were downloaded to `$MUT_WORK/fair/jqwik/lib` (not to the build), but running them was
blocked by the session's permission policy, in line with the instruction to skip when jqwik is not available offline.
`jqwik.sh` and `src-jqwik/.../JqwikGen.java` are written but **were never run**; no Part B number exists.

## Part C: from existing results

```bash
python3 fair/enase.py --append
```

Reads `bugs.fair.tsv`, `timing.tsv`, `<key>.fair.rows.tsv`, `<key>.status.tsv`, and `git HEAD:` native samples/rows
(as `report.py` tables 4 and 8). No new run.

## Part D: timing breakdown
