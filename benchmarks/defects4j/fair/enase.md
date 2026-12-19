<!-- ENASE extra evaluations: appended by fair/enase.py; everything above is report.py's -->

# ENASE extra evaluations

Appended by `fair/enase.py`; commands in [RUNS.md](RUNS.md). Nothing in TestGen, the specs, the adapters, the test strings or the mutant samples was changed. Part B (jqwik) was not run.

## 15.A Solving against value reuse on our 14 libraries (TestGen, RandPre, RandPre-pool)

Same information for every tool: the library's `.spec`, its adapter (`libraries/<key>/Helper.java`, the library itself) and the same test strings. Three string sets per library: **short** (the checked-in string the mutation experiments were run with, `git show d697f30^:specs/<Lib>.tests`), **long** (the 24-call string in `specs/<Lib>.tests`; 23 for ticketservice) and **family** (the 260 generated strings of `paper_mutation.md` part 9, `git f38b36b:genatc-mutation/operator-suites/teststrings/<key>/`; stack and queue were deleted from the working tree later). TestGen: one run, each string alone (`LibEval`, which only calls `GenatcMain.generate`). RandPre (`fair/src/.../RandPre.java`, unchanged): random values in the solver's domain, the first draw whose precondition holds on the real state is kept; **-pool**: with probability ½ a value seen earlier in the same string; budget 1000 draws per call, or (**timed**) the wall time TestGen took for that string in this run. Seeds 1–10. Tests are TestGen's JUnit form (PRE and POST assertions), scored natively as in `genatc-mutation` (`MutationRunner`'s rule: a failing PRE or POST assertion, an exception or a timeout kills) on the hand-written (`genatc-mutation/mutations/`) and generated (`genatc-mutation/operator-suites/`) mutants. A test that fails on the correct library (twice) is dropped before scoring.

**Not scored (no mutation run):** queue, mathlib, arraylib, linkedlist, heap, set, hashmap, bst, graph, lrucache, taskqueue, ticketservice, orderservice.

### A1. Completion: strings that gave a test (not rejected)

A string is completed when it gives a **valid** test: generated, and passing on the correct library (both baseline runs). TestGen: valid / strings, and separately the strings TestGen *generated* whose test fails on the correct library: genCTC returns a string with no input unchanged, without running SPF, so an out-of-order call (`pop` on an empty stack) becomes a test whose PRE assertion fails (`paper_mutation.md`'s "failed" column). RandPre checks every precondition on the real state, so it rejects those strings instead. RandPre variants: median (min–max) over the 10 seeds of valid / strings. The family has 260 strings per library. Source: `fair/enase.A.generation.tsv`.

| Library | Set | TestGen | TestGen: generated, fails on correct | RandPre | RandPre-pool | RandPre, TestGen's time | RandPre-pool, TestGen's time |
| --- | --- | --- | --- | --- | --- | --- | --- |
| stack | short | 1/1 | 0 | 1 (1–1)/1 | 1 (1–1)/1 | 1 (1–1)/1 | 1 (1–1)/1 |
| stack | long | 1/1 | 0 | 1 (1–1)/1 | 1 (1–1)/1 | 1 (1–1)/1 | 1 (1–1)/1 |
| stack | family | 78/260 | 24 | 78 (78–78)/260 | 78 (78–78)/260 | – | – |
| queue | short | 1/1 | 0 | 1 (1–1)/1 | 1 (1–1)/1 | – | – |
| queue | long | 1/1 | 0 | 1 (1–1)/1 | 1 (1–1)/1 | – | – |
| mathlib | short | 1/1 | 0 | 1 (1–1)/1 | 1 (1–1)/1 | 1 (1–1)/1 | 1 (1–1)/1 |
| mathlib | long | 1/1 | 0 | 1 (1–1)/1 | 1 (1–1)/1 | 1 (1–1)/1 | 1 (1–1)/1 |
| arraylib | short | 1/1 | 0 | 1 (0–1)/1 | 1 (0–1)/1 | 1 (1–1)/1 | 1 (1–1)/1 |
| arraylib | long | 1/1 | 0 | 0 (0–1)/1 | 1 (0–1)/1 | 1 (1–1)/1 | 1 (1–1)/1 |
| linkedlist | short | 1/1 | 0 | 1 (1–1)/1 | 1 (1–1)/1 | – | – |
| linkedlist | long | 1/1 | 0 | 1 (1–1)/1 | 1 (1–1)/1 | – | – |
| heap | short | 1/1 | 0 | 1 (1–1)/1 | 1 (1–1)/1 | – | – |
| heap | long | 1/1 | 0 | 1 (1–1)/1 | 1 (1–1)/1 | – | – |
| set | short | 1/1 | 0 | 1 (0–1)/1 | 1 (1–1)/1 | 1 (1–1)/1 | 1 (1–1)/1 |
| set | long | 1/1 | 0 | 0 (0–1)/1 | 1 (1–1)/1 | 1 (1–1)/1 | 1 (1–1)/1 |
| hashmap | short | 1/1 | 0 | 0.5 (0–1)/1 | 1 (1–1)/1 | 1 (1–1)/1 | 1 (1–1)/1 |
| hashmap | long | 1/1 | 0 | 0 (0–1)/1 | 1 (1–1)/1 | 1 (1–1)/1 | 1 (1–1)/1 |
| hashmap | family | 94/260 | 0 | 32 (22–39)/260 | 85 (84–89)/260 | – | – |
| ticketservice | short | 1/1 | 0 | 0 (0–0)/1 | 1 (1–1)/1 | 1 (1–1)/1 | 1 (1–1)/1 |
| ticketservice | long | 1/1 | 0 | 0 (0–0)/1 | 0 (0–0)/1 | 0 (0–0)/1 | 0 (0–0)/1 |
| ticketservice | family | 118/260 | 0 | 21 (19–22)/260 | 68 (65–70)/260 | – | – |
| orderservice | short | 1/1 | 0 | 0 (0–0)/1 | 1 (1–1)/1 | 1 (1–1)/1 | 1 (1–1)/1 |
| orderservice | long | 1/1 | 0 | 0 (0–0)/1 | 1 (1–1)/1 | 1 (1–1)/1 | 1 (1–1)/1 |
| orderservice | family | 43/260 | 0 | 5.5 (3–7)/260 | 48 (45–51)/260 | – | – |

### A2. Where the random variants reject strings TestGen completes

For each library: strings (short + long + family) that TestGen generated but the variant rejected in at least one seed, and the precondition clause of the call where it stopped (the first false clause of that call is not logged by RandPre, so the operation's precondition is shown, from the monitor's `contracts.tsv`, without `x != null` clauses). All rejections are REJECTED (no draw met the precondition within the budget) unless marked LIBRARY_EXCEPTION. Also the reverse: strings TestGen rejected but the variant generated (TestGen rejects a string only when SPF finds no solution, so this should be empty).

| Library | Variant | TestGen yes, variant no (string-seeds) | Blocking calls (count) | TestGen no, variant yes |
| --- | --- | --- | --- | --- |
| arraylib | RandPre | 11 | set [index >= 0 && index < length] (8), get [index >= 0 && index < length] (3) | 0 |
| arraylib | RandPre-pool | 2 | set [index >= 0 && index < length] (2) | 0 |
| set | RandPre | 12 | remove [E.contains(elem)] (12) | 0 |
| hashmap | RandPre | 644 | getOldValue [M.containsKey(key)] (409), remove [M.containsKey(key)] (235) | 0 |
| hashmap | RandPre-pool | 86 | remove [M.containsKey(key)] (51), getOldValue [M.containsKey(key)] (35) | 0 |
| ticketservice | RandPre | 991 | reserveSeats [Holds.containsKey(seatHoldId) && customerEmail == Holds.get(seatHoldId)] (718), findAndHoldSeats [numSeats > 0 && available >= numSeats] (273) | 0 |
| ticketservice | RandPre-pool | 514 | findAndHoldSeats [numSeats > 0 && available >= numSeats] (514) | 0 |
| ticketservice | RandPre, TestGen's time | 10 | findAndHoldSeats [numSeats > 0 && available >= numSeats] (10) | 0 |
| ticketservice | RandPre-pool, TestGen's time | 10 | findAndHoldSeats [numSeats > 0 && available >= numSeats] (10) | 0 |
| orderservice | RandPre | 402 | placeOrder [quantity > 0 && Stock.containsKey(sku) && Stock.get(sku) >= quantity] (292), stockLevel [Stock.containsKey(sku)] (86), ship [Open.containsKey(orderId)] (24) | 2 |
| orderservice | RandPre-pool | 0 |  | 47 |

### A3. Valid depth and generation time per string

Depth: calls in each kept test (= the string's length, since a string is kept whole or rejected); here the median and the total number of valid calls over the kept tests. Time: median ms per string (TestGen: wall time of `GenatcMain.generate`, monotonic clock; RandPre: its own `ms`). Seeded: median over seeds of the per-seed value.

| Library | Set | TestGen depth (total) | TestGen ms | RandPre depth (total) | RandPre ms | RandPre-pool depth (total) | RandPre-pool ms | RandPre, TestGen's time depth (total) | RandPre, TestGen's time ms | RandPre-pool, TestGen's time depth (total) | RandPre-pool, TestGen's time ms |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| stack | short | 4 (4) | 6896 | 4 (4) | 38.5 | 4 (4) | 29.5 | 4 (4) | 28 | 4 (4) | 25.5 |
| stack | long | 24 (24) | 16050 | 24 (24) | 32.5 | 24 (24) | 33 | 24 (24) | 27.5 | 24 (24) | 29 |
| stack | family | 5 (396) | 879.5 | 5 (396) | 0 | 5 (396) | 0 | – | – | – | – |
| queue | short | 5 (5) | 6488 | 5 (5) | 36.5 | 5 (5) | 30 | – | – | – | – |
| queue | long | 24 (24) | 18689 | 24 (24) | 33 | 24 (24) | 26.5 | – | – | – | – |
| mathlib | short | 4 (4) | 17696 | 4 (4) | 38.5 | 4 (4) | 29.5 | 4 (4) | 30 | 4 (4) | 27.5 |
| mathlib | long | 24 (24) | 64636 | 24 (24) | 64.5 | 24 (24) | 62.5 | 24 (24) | 62 | 24 (24) | 44.5 |
| arraylib | short | 5 (5) | 17597 | 5 (5) | 44 | 5 (5) | 40.5 | 5 (5) | 51 | 5 (5) | 34.5 |
| arraylib | long | 24 (24) | 52866 | 0 (0) | 72.5 | 24 (24) | 48 | 24 (24) | 59.5 | 24 (24) | 43 |
| linkedlist | short | 4 (4) | 8604 | 4 (4) | 28 | 4 (4) | 37.5 | – | – | – | – |
| linkedlist | long | 24 (24) | 28134 | 24 (24) | 34 | 24 (24) | 37 | – | – | – | – |
| heap | short | 5 (5) | 8051 | 5 (5) | 26.5 | 5 (5) | 22 | – | – | – | – |
| heap | long | 24 (24) | 20722 | 24 (24) | 30.5 | 24 (24) | 30 | – | – | – | – |
| set | short | 4 (4) | 10261 | 4 (4) | 50 | 4 (4) | 30.5 | 4 (4) | 42.5 | 4 (4) | 26.5 |
| set | long | 24 (24) | 40732 | 0 (0) | 74 | 24 (24) | 38.5 | 24 (24) | 58 | 24 (24) | 32.5 |
| hashmap | short | 4 (4) | 12783 | 2 (2) | 58 | 4 (4) | 29 | 4 (4) | 48 | 4 (4) | 26.5 |
| hashmap | long | 24 (24) | 50036 | 0 (0) | 85 | 24 (24) | 43 | 24 (24) | 72.5 | 24 (24) | 34 |
| hashmap | family | 5 (498) | 2838.5 | 5 (161) | 1.5 | 5 (447) | 2 | – | – | – | – |
| ticketservice | short | 4 (4) | 10008 | 0 (0) | 56.5 | 4 (4) | 29.5 | 4 (4) | 2131 | 4 (4) | 28 |
| ticketservice | long | 23 (23) | 45625 | 0 (0) | 71 | 0 (0) | 63 | 0 (0) | 45634 | 0 (0) | 45634 |
| ticketservice | family | 5 (600) | 4694.5 | 4 (79) | 3 | 5 (312) | 2 | – | – | – | – |
| orderservice | short | 4 (4) | 15166 | 0 (0) | 109.5 | 4 (4) | 112 | 4 (4) | 142 | 4 (4) | 88.5 |
| orderservice | long | 24 (24) | 56898 | 0 (0) | 87.5 | 24 (24) | 124.5 | 24 (24) | 267.5 | 24 (24) | 115.5 |
| orderservice | family | 5 (205) | 2921 | 4 (22) | 2 | 5 (230) | 2 | – | – | – | – |

### A4. Mutation score (hand-written + generated mutants)

Killed / valid mutants (a mutant that does not apply or compile is left out, for every tool alike). Seeded: median (min–max) over the 10 seeds. A12 = Vargha–Delaney of TestGen's one run against the 10 seeds (> 0.5: TestGen kills more). Source: `fair/enase.A.mutants.tsv` (one row per mutant and suite).


**short strings**

| Library | Mutants | TestGen | RandPre | A12 vs RandPre | RandPre-pool | A12 vs RandPre-pool | RandPre, TestGen's time | A12 vs RandPre, TestGen's time | RandPre-pool, TestGen's time | A12 vs RandPre-pool, TestGen's time |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| stack | 59 | 45 = 76.3% | 45 (45–45) | 0.50 (negligible) | 44 (44–44) | 1.00 (large) | – | – | – | – |
| **all** | 59 | 45 = 76.3% | 45 (45–45) = 76.3% | 0.50 (negligible) | 44 (44–44) = 74.6% | 1.00 (large) | – | – | – | – |

**long strings**

| Library | Mutants | TestGen | RandPre | A12 vs RandPre | RandPre-pool | A12 vs RandPre-pool | RandPre, TestGen's time | A12 vs RandPre, TestGen's time | RandPre-pool, TestGen's time | A12 vs RandPre-pool, TestGen's time |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| stack | 59 | 48 = 81.4% | 48 (48–48) | 0.50 (negligible) | 48 (48–48) | 0.50 (negligible) | – | – | – | – |
| **all** | 59 | 48 = 81.4% | 48 (48–48) = 81.4% | 0.50 (negligible) | 48 (48–48) = 81.4% | 0.50 (negligible) | – | – | – | – |

**family strings**

| Library | Mutants | TestGen | RandPre | A12 vs RandPre | RandPre-pool | A12 vs RandPre-pool | RandPre, TestGen's time | A12 vs RandPre, TestGen's time | RandPre-pool, TestGen's time | A12 vs RandPre-pool, TestGen's time |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| stack | 59 | 53 = 89.8% | 53 (53–53) | 0.50 (negligible) | 53 (53–53) | 0.50 (negligible) | – | – | – | – |
| **all** | 59 | 53 = 89.8% | 53 (53–53) = 89.8% | 0.50 (negligible) | 53 (53–53) = 89.8% | 0.50 (negligible) | – | – | – | – |

### A5. A12 of TestGen against each variant (completion and valid calls, all three sets)

Per library: completion = generated strings out of 262 (short + long + family); valid calls = total calls over the kept tests. TestGen's one run against the 10 seeds. Overall: the sums over the 14 libraries per seed.

| Library | RandPre: completion A12 | RandPre: calls A12 | RandPre-pool: completion A12 | RandPre-pool: calls A12 | RandPre, TestGen's time: completion A12 | RandPre, TestGen's time: calls A12 | RandPre-pool, TestGen's time: completion A12 | RandPre-pool, TestGen's time: calls A12 |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| stack | 0.50 (negligible) | 0.50 (negligible) | 0.50 (negligible) | 0.50 (negligible) | – | – | – | – |
| queue | 0.00 (large) | 0.00 (large) | 0.00 (large) | 0.00 (large) | – | – | – | – |
| mathlib | 0.00 (large) | 0.00 (large) | 0.00 (large) | 0.00 (large) | – | – | – | – |
| arraylib | 0.00 (large) | 0.00 (large) | 0.00 (large) | 0.00 (large) | – | – | – | – |
| linkedlist | 0.00 (large) | 0.00 (large) | 0.00 (large) | 0.00 (large) | – | – | – | – |
| heap | 0.00 (large) | 0.00 (large) | 0.00 (large) | 0.00 (large) | – | – | – | – |
| set | 0.00 (large) | 0.00 (large) | 0.00 (large) | 0.00 (large) | – | – | – | – |
| hashmap | 1.00 (large) | 1.00 (large) | 1.00 (large) | 1.00 (large) | – | – | – | – |
| ticketservice | 1.00 (large) | 1.00 (large) | 1.00 (large) | 1.00 (large) | – | – | – | – |
| orderservice | 1.00 (large) | 1.00 (large) | 0.00 (large) | 0.00 (large) | – | – | – | – |
| **all** | 0.00 (large) | 0.00 (large) | 0.00 (large) | 0.00 (large) | – | – | – | – |

Files: `fair/enase.A*.tsv`.

## 15.C Per-bug and per-run accounting (same-oracle setting)

### C1. Per real bug

Generation version: the bug's fixed version (`<bug>f`), for every tool. The long string is the first string of the class's `.tests` file; its status is TestGen's on that version (`fair/timing.tsv`, run 1), with the call that blocked it. Replay: each kept test runs twice on `<bug>f` (baseline check) and once on `<bug>b` (buggy version) under the monitor. TestGen: **D** detected, **n** not detected, **0** no test left after the baseline check, **–** no test (long string rejected). Seeded tools: seeds that detect it, of 10 (`fair/bugs.fair.tsv`). jqwik (Part B): not run.

| Bug | Long string on fixed version | TestGen long | TestGen + short | Randoop | EvoSuite def. | EvoSuite bb | Randoop 180 s | EvoSuite def. 180 s | EvoSuite bb 180 s | RandPre long | RandPre all | RandPre-pool long | RandPre-pool all | RandPre-timed long | RandPre-timed all | RandPre-pool-timed long | RandPre-pool-timed all |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| Collections-1 | Flat3MapDryRun (16 calls): GENERATED | 0 | n | 0/10 | 0/10 | 0/10 | 0/10 | 0/10 | 0/10 | 0/10 | 0/10 | 3/10 | 7/10 | 0/10 | 0/10 | 3/10 | 7/10 |
| Collections-5 | SetUniqueListDryRun (16 calls): INCORRECT_SEQUENCE, blocked at call 9 (indexOf): L.contains(e) | – | D | 0/10 | 0/10 | 0/10 | 0/10 | 0/10 | 0/10 | 0/10 | 2/10 | 0/10 | 1/10 | 0/10 | 10/10 | 0/10 | 10/10 |
| Collections-6 | Flat3MapDryRun (16 calls): GENERATED | D | D | 0/10 | 0/10 | 0/10 | 0/10 | 0/10 | 0/10 | 0/10 | 0/10 | 4/10 | 8/10 | 0/10 | 4/10 | 4/10 | 8/10 |
| Collections-15 | SetUniqueListDryRun (16 calls): INCORRECT_SEQUENCE, blocked at call 12 (removeElement): L.contains(e) | – | D | 0/10 | 2/10 | 3/10 | 0/10 | 5/10 | 0/10 | 0/10 | 8/10 | 8/10 | 10/10 | 6/10 | 10/10 | 9/10 | 10/10 |
| Collections-16 | SetUniqueListDryRun (16 calls): INCORRECT_SEQUENCE, blocked at call 12 (removeElement): L.contains(e) | – | D | 0/10 | 0/10 | 0/10 | 0/10 | 0/10 | 0/10 | 0/10 | 0/10 | 0/10 | 0/10 | 0/10 | 10/10 | 0/10 | 10/10 |
| Collections-19 | SetUniqueListDryRun (16 calls): GENERATED | D | D | 0/10 | 4/10 | 5/10 | 0/10 | 4/10 | 6/10 | 0/10 | 0/10 | 1/10 | 3/10 | 4/10 | 6/10 | 1/10 | 5/10 |
| Collections-21 | SetUniqueListDryRun (16 calls): GENERATED | n | D | 0/10 | 0/10 | 0/10 | 0/10 | 0/10 | 0/10 | 0/10 | 0/10 | 0/10 | 0/10 | 0/10 | 10/10 | 0/10 | 10/10 |
| Lang-59 | StrBuilderDryRun (17 calls): GENERATED | n | n | 0/10 | 0/10 | 0/10 | 0/10 | 0/10 | 0/10 | 0/10 | 0/10 | 0/10 | 0/10 | 0/10 | 0/10 | 0/10 | 0/10 |
| Lang-61 | StrBuilderDryRun (17 calls): GENERATED | n | n | 0/10 | 3/10 | 5/10 | 0/10 | 4/10 | 3/10 | 1/10 | 3/10 | 3/10 | 3/10 | 2/10 | 4/10 | 3/10 | 3/10 |
| Collections-22 | ListOrderedMapDryRun (16 calls): GENERATED | n | n | 0/10 | 0/10 | 0/10 | 0/10 | 0/10 | 0/10 | 0/10 | 0/10 | 1/10 | 1/10 | 0/10 | 0/10 | 1/10 | 3/10 |
| Collections-20 | TreeListDryRun (16 calls): GENERATED | D | D | 0/10 | 0/10 | 0/10 | 0/10 | 0/10 | 0/10 | 2/10 | 3/10 | 5/10 | 5/10 | 2/10 | 3/10 | 5/10 | 5/10 |
| Collections-4 | MultiValueMapDryRun (16 calls): GENERATED | D | D | 10/10 | 10/10 | 10/10 | 10/10 | 10/10 | 10/10 | 4/10 | 10/10 | 10/10 | 10/10 | 10/10 | 10/10 | 10/10 | 10/10 |
| **Bugs per run: median (min–max); any seed** |  | 4 | 8 | 1 (1–1); 1 | 2 (1–4); 4 | 2 (1–4); 4 | 1 (1–1); 1 | 2 (1–4); 4 | 2 (1–3); 3 | 0 (0–2); 3 | 2.5 (1–4); 5 | 4 (2–5); 8 | 5 (3–6); 9 | 2 (2–3); 5 | 7 (5–8); 9 | 4 (2–5); 8 | 8 (7–9); 11 |

File: `fair/enase.C1.bugs.tsv`.

### C2. Same-oracle kills by cause

From `fair/<key>.fair.rows.tsv` (all 7 classes, 1224 scored mutants). One row per (mutant, suite); a killed row names the first kill of that suite. Cause: **POST** = a postcondition clause is false on a valid call (message `POST …`); **exception** = the library threw on a valid call (`THROW …`) or evaluating a clause threw (`POSTX …`); **PRE div.** = a precondition false on a call that was valid on the fixed version; **timeout**. Seeded tools: summed over the 10 seeds (so the counts are suite-kills, not mutants). Share = of that tool's suite-kills.

| Tool | Suite-kills | POST | Exception | PRE div. | Timeout |
| --- | --- | --- | --- | --- | --- |
| TestGen, long string | 486 | 275 (56.6%) | 182 (37.4%) | 29 (6.0%) | 0 (0.0%) |
| TestGen, + short strings | 504 | 284 (56.3%) | 191 (37.9%) | 29 (5.8%) | 0 (0.0%) |
| Randoop | 1810 | 1039 (57.4%) | 671 (37.1%) | 100 (5.5%) | 0 (0.0%) |
| EvoSuite, default | 2466 | 1498 (60.7%) | 863 (35.0%) | 105 (4.3%) | 0 (0.0%) |
| EvoSuite, black-box | 2676 | 1535 (57.4%) | 1034 (38.6%) | 107 (4.0%) | 0 (0.0%) |
| Randoop, 180 s | 1810 | 1039 (57.4%) | 671 (37.1%) | 100 (5.5%) | 0 (0.0%) |
| EvoSuite, default, 180 s | 2556 | 1512 (59.2%) | 940 (36.8%) | 104 (4.1%) | 0 (0.0%) |
| EvoSuite, black-box, 180 s | 2577 | 1476 (57.3%) | 996 (38.6%) | 105 (4.1%) | 0 (0.0%) |
| RandPre, long | 1300 | 592 (45.5%) | 649 (49.9%) | 57 (4.4%) | 2 (0.2%) |
| RandPre, all | 2411 | 1168 (48.4%) | 1142 (47.4%) | 99 (4.1%) | 2 (0.1%) |
| RandPre-pool, long | 4346 | 2648 (60.9%) | 1408 (32.4%) | 286 (6.6%) | 4 (0.1%) |
| RandPre-pool, all | 4804 | 2799 (58.3%) | 1680 (35.0%) | 321 (6.7%) | 4 (0.1%) |
| RandPre-timed, long | 3018 | 1804 (59.8%) | 1109 (36.7%) | 97 (3.2%) | 8 (0.3%) |
| RandPre-timed, all | 4027 | 2319 (57.6%) | 1519 (37.7%) | 181 (4.5%) | 8 (0.2%) |
| RandPre-pool-timed, long | 4552 | 2801 (61.5%) | 1457 (32.0%) | 290 (6.4%) | 4 (0.1%) |
| RandPre-pool-timed, all | 5129 | 2942 (57.4%) | 1859 (36.2%) | 324 (6.3%) | 4 (0.1%) |

File: `fair/enase.C2.kill-causes.tsv`.

### C3. Sensitivity: kills that rest only on a fixed value no longer being valid

Every tool's tests replay values fixed on the fixed version (keys, elements, indexes). On a mutant, a PRE divergence on a **membership** clause (`contains(..)`, `containsKey(..)`, possibly negated, on an argument) means the fixed value is no longer (or now) present: the kill rests on the fixed value rather than on a returned value. The middle column drops those kills; the last drops every PRE divergence. A row names only a suite's *first* kill, so a dropped kill may hide a later POST kill in the same suite: both columns are lower bounds. Denominator: **1224** scored mutants (all 7 classes). Seeded tools: median (min–max) of the 10 per-run totals.

| Tool | All kills (of 1224) | Without membership PRE div. | Without any PRE div. |
| --- | --- | --- | --- |
| TestGen, long string | 486 = 39.7% | 458 = 37.4% | 457 = 37.3% |
| TestGen, + short strings | 504 = 41.2% | 476 = 38.9% | 475 = 38.8% |
| Randoop | 181 (181–181) = 14.8% | 171 (171–171) = 14.0% | 171 (171–171) = 14.0% |
| EvoSuite, default | 244.5 (192–329) = 20.0% | 234.5 (182–318) = 19.2% | 234.5 (182–318) = 19.2% |
| EvoSuite, black-box | 263 (218–308) = 21.5% | 252.5 (207–298) = 20.6% | 252.5 (207–298) = 20.6% |
| Randoop, 180 s | 181 (181–181) = 14.8% | 171 (171–171) = 14.0% | 171 (171–171) = 14.0% |
| EvoSuite, default, 180 s | 246 (213–325) = 20.1% | 236 (203–313) = 19.3% | 236 (203–313) = 19.3% |
| EvoSuite, black-box, 180 s | 270 (214–284) = 22.1% | 259 (204–274) = 21.2% | 259 (204–274) = 21.2% |
| RandPre, long | 129.5 (0–299) = 10.6% | 124 (0–288) = 10.1% | 124 (0–288) = 10.1% |
| RandPre, all | 255.5 (96–342) = 20.9% | 244 (95–330) = 19.9% | 244 (95–329) = 19.9% |
| RandPre-pool, long | 459 (322–503) = 37.5% | 427.5 (301–474) = 34.9% | 426.5 (301–474) = 34.8% |
| RandPre-pool, all | 506 (381–524) = 41.3% | 473 (359–494) = 38.6% | 472.5 (359–494) = 38.6% |
| RandPre-timed, long | 297 (218–402) = 24.3% | 286.5 (216–385) = 23.4% | 286 (216–384) = 23.4% |
| RandPre-timed, all | 423.5 (291–463) = 34.6% | 403.5 (282–441) = 33.0% | 403.5 (282–440) = 33.0% |
| RandPre-pool-timed, long | 485 (370–503) = 39.6% | 453.5 (349–474) = 37.1% | 452.5 (349–474) = 37.0% |
| RandPre-pool-timed, all | 525.5 (404–537) = 42.9% | 491.5 (382–507) = 40.2% | 491 (382–507) = 40.1% |

File: `fair/enase.C3.sensitivity.tsv` (per-run lists, seeds 1..10 in order).

### C4. Native and same-oracle on the identical common mutant set

Common set = the mutants scored both in the committed native sample (`git HEAD:benchmarks/defects4j/mutation/<key>.status.tsv`) and in the sample the same-oracle run scored: **1121** mutants (setuniquelist 86, setuniquelist4 79, flat3map 289, multivaluemap 94, treelist 208, listorderedmap4 69, strbuilder 296). Native kills from `git HEAD:…/mutation/<key>.rows.tsv` (EvoSuite natively: one setting, suites `evosuite-s<seed>`), same-oracle kills from `fair/<key>.fair.rows.tsv`. Seeded: median (min–max) of the per-run totals; a run counts only if it has rows for all 7 classes (native EvoSuite seeds 2 and 8 miss one class and are left out). Every percentage has denominator 1121.

| Tool | Native killed (of 1121) | Same-oracle killed (of 1121) | Same-oracle without membership PRE div. |
| --- | --- | --- | --- |
| TestGen, long string | 453 = 40.4% | 441 = 39.3% | 418 = 37.3% |
| TestGen, + short strings | 471 = 42.0% | 459 = 40.9% | 436 = 38.9% |
| Randoop | 420 (376–465) = 37.5% | 166 (166–166) = 14.8% | 160 (160–160) = 14.3% |
| EvoSuite (native) / default (same-oracle) | 644.5 (577–703) = 57.5% | 227.5 (175–302) = 20.3% | 221.5 (169–295) = 19.8% |
| EvoSuite (native) / black-box (same-oracle) | 644.5 (577–703) = 57.5% | 241.5 (192–281) = 21.5% | 235 (185–275) = 21.0% |

File: `fair/enase.C4.common-set.tsv`.

