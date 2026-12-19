#!/usr/bin/env python3
"""ENASE extra evaluations (Parts A, C, D; Part B was not run). Reads existing result files and the new runs'
outputs, writes new TSV files next to the existing results (fair/enase.*.tsv, ../../../enase.*.tsv) and fair/enase.md,
and with --append puts fair/enase.md at the end of fair/REPORT.md (only the section after the marker is ever
replaced; the sections before it are not touched).

    python3 fair/enase.py [--append]           (from benchmarks/defects4j)

Standard library only. Every number comes from a file named in the text next to it.
"""
import csv
import io
import os
import re
import statistics
import subprocess
import sys
from collections import defaultdict, OrderedDict

FAIR = os.path.dirname(os.path.abspath(__file__))
D4J = os.path.dirname(FAIR)
ROOT = os.path.dirname(os.path.dirname(D4J))
MUT_WORK = os.environ.get("MUT_WORK", os.path.expanduser("~/.cache/testgen-d4j-mutation"))
LW = os.path.join(MUT_WORK, "fair", "libs")
MARKER = "<!-- ENASE extra evaluations: appended by fair/enase.py; everything above is report.py's -->"
SEEDS = [str(i) for i in range(1, 11)]

sys.path.insert(0, FAIR)
import report as R  # noqa: E402  (helpers only: CLASSES, a12, a12_word, read_tsv, git_tsv; main() is not run)


def tsv(path):
    return R.read_tsv(path)


def write_tsv(path, header, rows):
    with open(path, "w", newline="", encoding="utf-8") as f:
        f.write("\t".join(header) + "\n")
        for r in rows:
            f.write("\t".join(str(x) for x in r) + "\n")


def pct(k, n):
    return "–" if not n else f"{100.0 * k / n:.1f}%"


def med(xs):
    if not xs:
        return None
    m = statistics.median(xs)
    return int(m) if m == int(m) else round(m, 1)


def mmm(xs, fmt=lambda v: str(v)):
    if not xs:
        return "–"
    return f"{fmt(med(xs))} ({fmt(min(xs))}–{fmt(max(xs))})"


def a12s(x, ys):
    """A12 of a deterministic value (TestGen, one run) against a seeded sample."""
    a = R.a12([x], ys)
    return "–" if a is None else f"{a:.2f} ({R.a12_word(a)})"


# ─────────────────────────────────────────────────────────────────────────────
# Part C: per-bug and per-run accounting (existing same-oracle results)
# ─────────────────────────────────────────────────────────────────────────────

BUG_TOOLS = [("randoop", "Randoop"), ("evosuite-default", "EvoSuite def."), ("evosuite-blackbox", "EvoSuite bb"),
             ("randoop-b180", "Randoop 180 s"), ("evosuite-default-b180", "EvoSuite def. 180 s"),
             ("evosuite-blackbox-b180", "EvoSuite bb 180 s"),
             ("randpre-long", "RandPre long"), ("randpre-all", "RandPre all"),
             ("randpre-pool-long", "RandPre-pool long"), ("randpre-pool-all", "RandPre-pool all"),
             ("randpre-timed-long", "RandPre-timed long"), ("randpre-timed-all", "RandPre-timed all"),
             ("randpre-pool-timed-long", "RandPre-pool-timed long"), ("randpre-pool-timed-all", "RandPre-pool-timed all")]
MUT_TOOLS = [("testgen-long", "TestGen, long string", False), ("testgen-all", "TestGen, + short strings", False),
             ("randoop", "Randoop", True), ("evosuite-default", "EvoSuite, default", True),
             ("evosuite-blackbox", "EvoSuite, black-box", True), ("randoop-b180", "Randoop, 180 s", True),
             ("evosuite-default-b180", "EvoSuite, default, 180 s", True),
             ("evosuite-blackbox-b180", "EvoSuite, black-box, 180 s", True),
             ("randpre-long", "RandPre, long", True), ("randpre-all", "RandPre, all", True),
             ("randpre-pool-long", "RandPre-pool, long", True), ("randpre-pool-all", "RandPre-pool, all", True),
             ("randpre-timed-long", "RandPre-timed, long", True), ("randpre-timed-all", "RandPre-timed, all", True),
             ("randpre-pool-timed-long", "RandPre-pool-timed, long", True),
             ("randpre-pool-timed-all", "RandPre-pool-timed, all", True)]
MEMBERSHIP = re.compile(r"\b(contains|containsKey|containsValue)\s*\(")


def cause_of(row):
    """Kill cause of a same-oracle row: POST, EXCEPTION (the library threw, or evaluating a clause threw),
    PRE_DIVERGENCE, TIMEOUT."""
    if row["kind"] == "PRE_DIVERGENCE":
        return "PRE_DIVERGENCE"
    if row["kind"] == "TIMEOUT":
        return "TIMEOUT"
    m = row["message"]
    if m.startswith("POST "):
        return "POST"
    if m.startswith("POSTX ") or m.startswith("THROW ") or m.startswith("PREX "):
        return "EXCEPTION"
    return "OTHER:" + m.split(" ")[0]


def pre_div_clause(row):
    m = row["message"]
    m = re.sub(r"^PRE_DIVERGENCE[^:]*:\s*", "", m)
    return m


def part_c(md):
    keys = [k for k, _, _ in R.CLASSES]
    label = {k: f"{l} ({v})" for k, l, v in R.CLASSES}
    scored = {}
    for k in keys:
        own = os.path.join(FAIR, f"{k}.status.tsv")
        src = own if os.path.exists(own) else os.path.join(D4J, "mutation", f"{k}.status.tsv")
        scored[k] = {r["id"] for r in tsv(src) if r["status"] == "VALID" and r["sampled"] == "yes"}
    n_all = sum(len(v) for v in scored.values())
    rows = {k: tsv(os.path.join(FAIR, f"{k}.fair.rows.tsv")) for k in keys}
    # native sample at HEAD and the shared (common) set, as report.py's tables 4 and 8
    shared = {}
    for k in keys:
        hs = R.git_tsv(D4J, f"mutation/{k}.status.tsv")
        shared[k] = {r["id"] for r in hs if r["status"] == "VALID" and r["sampled"] == "yes"} & scored[k]
    n_sh = sum(len(v) for v in shared.values())

    kill = defaultdict(dict)   # (key, suite) -> id -> row
    suites = defaultdict(set)
    for k in keys:
        for r in rows[k]:
            suites[k].add(r["suite"])
            if r["outcome"] == "KILLED" and r["id"] in scored[k]:
                kill[(k, r["suite"])][r["id"]] = r

    def suites_of(tool, seeded):
        return [f"{tool}-s{s}" for s in SEEDS] if seeded else [tool]

    # ── C2: kills by cause ──
    md.append("### C2. Same-oracle kills by cause\n")
    md.append(f"From `fair/<key>.fair.rows.tsv` (all 7 classes, {n_all} scored mutants). One row per (mutant, suite); "
              "a killed row names the first kill of that suite. Cause: **POST** = a postcondition clause is false on a "
              "valid call (message `POST …`); **exception** = the library threw on a valid call (`THROW …`) or "
              "evaluating a clause threw (`POSTX …`); **PRE div.** = a precondition false on a call that was valid on "
              "the fixed version; **timeout**. Seeded tools: summed over the 10 seeds (so the counts are suite-kills, "
              "not mutants). Share = of that tool's suite-kills.\n")
    md.append("| Tool | Suite-kills | POST | Exception | PRE div. | Timeout |")
    md.append("| --- | --- | --- | --- | --- | --- |")
    c2rows = []
    for tool, lab, seeded in MUT_TOOLS:
        cnt = defaultdict(int)
        for k in keys:
            for s in suites_of(tool, seeded):
                for r in kill[(k, s)].values():
                    cnt[cause_of(r)] += 1
        tot = sum(cnt.values())
        if not tot:
            continue
        c2rows.append([tool, tot, cnt["POST"], cnt["EXCEPTION"], cnt["PRE_DIVERGENCE"], cnt["TIMEOUT"],
                       sum(v for c, v in cnt.items() if c.startswith("OTHER"))])
        md.append(f"| {lab} | {tot} | {cnt['POST']} ({pct(cnt['POST'], tot)}) | {cnt['EXCEPTION']} "
                  f"({pct(cnt['EXCEPTION'], tot)}) | {cnt['PRE_DIVERGENCE']} ({pct(cnt['PRE_DIVERGENCE'], tot)}) | "
                  f"{cnt['TIMEOUT']} ({pct(cnt['TIMEOUT'], tot)}) |")
    write_tsv(os.path.join(FAIR, "enase.C2.kill-causes.tsv"),
              ["tool", "suite_kills", "post", "exception", "pre_divergence", "timeout", "other"], c2rows)
    md.append("\nFile: `fair/enase.C2.kill-causes.tsv`.\n")

    # ── C3: sensitivity (fixed ids) and C4: both settings on the common set ──
    def score_set(k, s, universe, drop):
        ids = set()
        for i, r in kill[(k, s)].items():
            if i not in universe:
                continue
            if drop == "member" and r["kind"] == "PRE_DIVERGENCE" and MEMBERSHIP.search(pre_div_clause(r)):
                continue
            if drop == "prediv" and r["kind"] == "PRE_DIVERGENCE":
                continue
            ids.add(i)
        return ids

    def tool_scores(tool, seeded, universe, drop):
        """per run (seed): killed over all classes"""
        out = []
        for s in suites_of(tool, seeded):
            if not all(s in suites[k] for k in keys):
                continue
            out.append(sum(len(score_set(k, s, universe[k], drop)) for k in keys))
        return out

    md.append("### C3. Sensitivity: kills that rest only on a fixed value no longer being valid\n")
    md.append("Every tool's tests replay values fixed on the fixed version (keys, elements, indexes). On a mutant, a "
              "PRE divergence on a **membership** clause (`contains(..)`, `containsKey(..)`, possibly negated, on an "
              "argument) means the fixed value is no longer (or now) present: the kill rests on the fixed value "
              "rather than on a returned value. The middle column drops those kills; the last drops every PRE "
              "divergence. A row names only a suite's *first* kill, so a dropped kill may hide a later POST kill in "
              "the same suite: both columns are lower bounds. Denominator: "
              f"**{n_all}** scored mutants (all 7 classes). Seeded tools: median (min–max) of the 10 per-run "
              "totals.\n")
    md.append(f"| Tool | All kills (of {n_all}) | Without membership PRE div. | Without any PRE div. |")
    md.append("| --- | --- | --- | --- |")
    c3rows = []
    uni_all = scored
    for tool, lab, seeded in MUT_TOOLS:
        a = tool_scores(tool, seeded, uni_all, None)
        if not a:
            continue
        b = tool_scores(tool, seeded, uni_all, "member")
        c = tool_scores(tool, seeded, uni_all, "prediv")
        f = lambda xs: mmm(xs) + f" = {pct(med(xs), n_all)}" if seeded else f"{xs[0]} = {pct(xs[0], n_all)}"
        md.append(f"| {lab} | {f(a)} | {f(b)} | {f(c)} |")
        c3rows.append([tool, n_all, ",".join(map(str, a)), ",".join(map(str, b)), ",".join(map(str, c))])
    write_tsv(os.path.join(FAIR, "enase.C3.sensitivity.tsv"),
              ["tool", "denominator", "killed_per_run", "killed_without_membership_prediv", "killed_without_any_prediv"],
              c3rows)
    md.append("\nFile: `fair/enase.C3.sensitivity.tsv` (per-run lists, seeds 1..10 in order).\n")

    # C4: native vs same-oracle, identical common set
    nat = defaultdict(dict)
    for k in keys:
        for r in R.git_tsv(D4J, f"mutation/{k}.rows.tsv"):
            nat[(k, r["suite"])]
            if r["outcome"] == "KILLED" and r["id"] in shared[k]:
                nat[(k, r["suite"])][r["id"]] = r
    md.append("### C4. Native and same-oracle on the identical common mutant set\n")
    md.append(f"Common set = the mutants scored both in the committed native sample (`git HEAD:benchmarks/defects4j/"
              f"mutation/<key>.status.tsv`) and in the sample the same-oracle run scored: **{n_sh}** mutants "
              f"({', '.join(f'{k} {len(shared[k])}' for k in keys)}). Native kills from `git HEAD:…/mutation/<key>.rows.tsv` "
              "(EvoSuite natively: one setting, suites `evosuite-s<seed>`), same-oracle kills from "
              "`fair/<key>.fair.rows.tsv`. Seeded: median (min–max) of the per-run totals; a run counts only if it "
              "has rows for all 7 classes (native EvoSuite seeds 2 and 8 miss one class and are left out). Every "
              f"percentage has denominator {n_sh}.\n")
    md.append(f"| Tool | Native killed (of {n_sh}) | Same-oracle killed (of {n_sh}) | Same-oracle without membership PRE div. |")
    md.append("| --- | --- | --- | --- |")
    c4rows = []
    pairs = [("testgen-long", "testgen-long", "TestGen, long string", False),
             ("testgen-all", "testgen-all", "TestGen, + short strings", False),
             ("randoop", "randoop", "Randoop", True),
             ("evosuite", "evosuite-default", "EvoSuite (native) / default (same-oracle)", True),
             ("evosuite", "evosuite-blackbox", "EvoSuite (native) / black-box (same-oracle)", True)]
    for ntool, ftool, lab, seeded in pairs:
        nx = []
        for s in suites_of(ntool, seeded):
            if all((k, s) in nat for k in keys):
                nx.append(sum(len(nat[(k, s)]) for k in keys))
        fx = tool_scores(ftool, seeded, shared, None)
        fm = tool_scores(ftool, seeded, shared, "member")
        f = (lambda xs: (mmm(xs) + f" = {pct(med(xs), n_sh)}") if xs else "–") if seeded else \
            (lambda xs: f"{xs[0]} = {pct(xs[0], n_sh)}" if xs else "–")
        md.append(f"| {lab} | {f(nx)} | {f(fx)} | {f(fm)} |")
        c4rows.append([ntool, ftool, n_sh, ",".join(map(str, nx)), ",".join(map(str, fx)), ",".join(map(str, fm))])
    write_tsv(os.path.join(FAIR, "enase.C4.common-set.tsv"),
              ["native_tool", "same_oracle_tool", "denominator", "native_killed_per_run", "same_oracle_killed_per_run",
               "same_oracle_without_membership_prediv"], c4rows)
    md.append("\nFile: `fair/enase.C4.common-set.tsv`.\n")


def part_c_bugs(md):
    bugs_rows = tsv(os.path.join(FAIR, "bugs.fair.tsv"))
    timing = tsv(os.path.join(FAIR, "timing.tsv"))
    order = [r["bug"] for r in R.read_tsv_csv(os.path.join(D4J, "bugs.csv"))]
    res = defaultdict(dict)   # bug -> suite -> result
    for r in bugs_rows:
        res[r["bug"]][r["suite"]] = r["result"]
    first = {}
    for r in timing:
        if r["run"] == "1" and r["scope"] not in first:
            first[r["scope"]] = r
    md.append("### C1. Per real bug\n")
    md.append("Generation version: the bug's fixed version (`<bug>f`), for every tool. The long string is the first "
              "string of the class's `.tests` file; its status is TestGen's on that version (`fair/timing.tsv`, run "
              "1), with the call that blocked it. Replay: each kept test runs twice on `<bug>f` (baseline check) and "
              "once on `<bug>b` (buggy version) under the monitor. TestGen: **D** detected, **n** not detected, "
              "**0** no test left after the baseline check, **–** no test (long string rejected). Seeded tools: "
              "seeds that detect it, of 10 (`fair/bugs.fair.tsv`). jqwik (Part B): not run.\n")
    head = ["Bug", "Long string on fixed version", "TestGen long", "TestGen + short"] + [l for _, l in BUG_TOOLS]
    md.append("| " + " | ".join(head) + " |")
    md.append("|" + " --- |" * len(head))
    out = []

    def tg(v):
        return {"DETECTED": "D", "NOT_DETECTED": "n", "NO_TESTS": "0"}.get(v, "–")

    per_run = defaultdict(lambda: defaultdict(int))   # tool -> seed -> bugs detected
    any_seed = defaultdict(int)
    tg_count = defaultdict(int)
    for bug in order:
        t = first.get(bug)
        ls = "?" if not t else (f"{t['string']} ({t['calls']} calls): {t['status']}"
                                + (f", blocked at {re.sub(r'^INCORRECT SEQUENCE: ', '', t['detail'])}"
                                   if t["status"] != "GENERATED" else ""))
        cells = [bug, ls, tg(res[bug].get("testgen-long")), tg(res[bug].get("testgen-all"))]
        for s in ("testgen-long", "testgen-all"):
            if res[bug].get(s) == "DETECTED":
                tg_count[s] += 1
        row = [bug, f"{bug}f", t["string"] if t else "", t["calls"] if t else "", t["status"] if t else "",
               t["detail"] if t else "", f"{bug}f x2, {bug}b", res[bug].get("testgen-long", "-"),
               res[bug].get("testgen-all", "-")]
        for tool, _ in BUG_TOOLS:
            ds = [s for s in SEEDS if res[bug].get(f"{tool}-s{s}") == "DETECTED"]
            have = [s for s in SEEDS if f"{tool}-s{s}" in res[bug]]
            for s in ds:
                per_run[tool][s] += 1
            if ds:
                any_seed[tool] += 1
            cells.append(f"{len(ds)}/{len(have)}" if have else "–")
            row.append(f"{len(ds)}/{len(have)}" if have else "-")
        md.append("| " + " | ".join(cells) + " |")
        out.append(row)
    tot = ["**Bugs per run: median (min–max); any seed**", "", str(tg_count["testgen-long"]), str(tg_count["testgen-all"])]
    for tool, _ in BUG_TOOLS:
        xs = [per_run[tool][s] for s in SEEDS]
        tot.append(f"{mmm(xs)}; {any_seed[tool]}")
    md.append("| " + " | ".join(tot) + " |")
    write_tsv(os.path.join(FAIR, "enase.C1.bugs.tsv"),
              ["bug", "generation_version", "long_string", "calls", "long_status", "long_detail", "replay_versions",
               "testgen_long", "testgen_all"] + [t for t, _ in BUG_TOOLS], out)
    md.append("\nFile: `fair/enase.C1.bugs.tsv`.\n")


# ─────────────────────────────────────────────────────────────────────────────
# Part A: the 14 libraries
# ─────────────────────────────────────────────────────────────────────────────

LIBS = ["stack", "queue", "mathlib", "arraylib", "linkedlist", "heap", "set", "hashmap", "bst", "graph", "lrucache",
        "taskqueue", "ticketservice", "orderservice"]
SETS = ["short", "long", "family"]
VARIANTS = [("randpre", "RandPre"), ("randpre-pool", "RandPre-pool"), ("randpre-timed", "RandPre, TestGen's time"),
            ("randpre-pool-timed", "RandPre-pool, TestGen's time")]


def part_a(md):
    if not os.path.isdir(LW):
        md.append("Part A: no results (scratch folder missing).\n")
        return
    # generation rows
    gen = []   # library set tool seed string idx calls status at_call ms
    tg_rows = {}
    for k in LIBS:
        for st in SETS:
            f = os.path.join(LW, k, f"testgen-{st}", "rows.tsv")
            if not os.path.exists(f):
                continue
            for line in open(f, encoding="utf-8"):
                c = line.rstrip("\n").split("\t")
                # key set idx name calls status rounds spf_runs spf_ms total_ms class detail
                at = ""
                m = re.search(r"call (\d+) \((\w+)\)", c[11] if len(c) > 11 else "")
                if m:
                    at = f"{m.group(1)}:{m.group(2)}"
                tg_rows[(k, st, c[3])] = c
            # a generated test that fails on the correct library (LibMut's baseline, run twice) is not a valid test:
            # genCTC returns a string with no input unchanged, without running SPF, so e.g. `pop` on an empty stack
            # becomes a test whose PRE assertion fails
            fc = os.path.join(LW, k, "score", "fail-on-correct.tsv")
            bad = set()
            if os.path.exists(fc):
                for line in open(fc, encoding="utf-8"):
                    f2 = line.rstrip("\n").split("\t")
                    if f2[1] == f"testgen-{st}":
                        bad.add(f2[2].rsplit(".", 1)[-1])
            for (kk, ss, name), c in tg_rows.items():
                if kk == k and ss == st:
                    if c[5] == "GENERATED" and c[10] in bad:
                        c[5] = "GENERATED_FAILS_ON_CORRECT"
                    m = re.search(r"call (\d+) \((\w+)\)", c[11] if len(c) > 11 else "")
                    at = f"{m.group(1)}:{m.group(2)}" if m else ""
                    gen.append([k, st, "testgen", "-", c[3], c[2], c[4], c[5], at, c[9], c[8], (c[11] if len(c) > 11 else "")])
    rp = {}
    for k in LIBS:
        for st in SETS:
            for tool, _ in VARIANTS:
                for s in SEEDS:
                    f = os.path.join(LW, k, f"{tool}-{st}-s{s}", "randpre.tsv")
                    if not os.path.exists(f):
                        continue
                    for r in tsv(f):
                        rp[(k, st, tool, s, r["string"])] = r
                        gen.append([k, st, tool, s, r["string"], "", r["calls"], r["status"], r["at_call"], r["ms"],
                                    r["draws_total"], r["draws_per_call"]])
    write_tsv(os.path.join(FAIR, "enase.A.generation.tsv"),
              ["library", "set", "tool", "seed", "string", "index", "calls", "status", "at_call", "ms",
               "spf_ms_or_draws_total", "detail_or_draws_per_call"], gen)

    # baseline + mutation rows
    base = {}
    kills = defaultdict(set)     # (lib, suite) -> killed mutant ids (hand+gen, valid)
    valid = defaultdict(set)     # lib -> mutant ids valid (compile + apply)
    origin = {}
    have_score = set()
    mut_rows_out = []
    for k in LIBS:
        f = os.path.join(LW, k, "score", "rows.tsv")
        if not os.path.exists(f):
            continue
        have_score.add(k)
        for r in tsv(os.path.join(LW, k, "score", "baseline.tsv")):
            base[(k, r["suite"])] = r
        for r in tsv(f):
            origin[(k, r["mutant"])] = r["origin"]
            if r["status"] != "INVALID":
                valid[k].add(r["mutant"])
            if r["status"] == "KILLED":
                kills[(k, r["suite"])].add(r["mutant"])
            mut_rows_out.append([k, r["mutant"], r["origin"], r["operator"], r["suite"], r["status"], r["kind"], r["test"]])
    write_tsv(os.path.join(FAIR, "enase.A.mutants.tsv"),
              ["library", "mutant", "origin", "operator", "suite", "status", "kind", "test"], mut_rows_out)
    write_tsv(os.path.join(FAIR, "enase.A.baseline.tsv"), ["library", "suite", "tests", "fail_on_correct", "flaky", "kept"],
              [[k, s, r["tests"], r["fail_on_correct"], r["flaky"], r["kept"]] for (k, s), r in sorted(base.items())])

    tg_ix = defaultdict(list)
    for (kk, ss, _), c in tg_rows.items():
        tg_ix[(kk, ss)].append(c)
    rp_ix = defaultdict(list)
    for (kk, ss, tt, sd, _), r in rp.items():
        rp_ix[(kk, ss, tt, sd)].append(r)

    def comp(k, st, tool, s=None):
        """(generated, strings) for one run"""
        if tool == "testgen":
            rs = tg_ix[(k, st)]
            return sum(1 for c in rs if c[5] == "GENERATED"), len(rs)
        rs = rp_ix[(k, st, tool, s)]
        return sum(1 for r in rs if r["status"] == "GENERATED"), len(rs)

    def depths(k, st, tool, s=None):
        if tool == "testgen":
            return [int(c[4]) for c in tg_ix[(k, st)] if c[5] == "GENERATED"]
        return [int(r["calls"]) for r in rp_ix[(k, st, tool, s)] if r["status"] == "GENERATED"]

    def times(k, st, tool, s=None):
        if tool == "testgen":
            return [int(c[9]) for c in tg_ix[(k, st)]]
        return [int(r["ms"]) for r in rp_ix[(k, st, tool, s)]]

    def suite(st, tool, s=None):
        return f"testgen-{st}" if tool == "testgen" else f"{tool}-{st}-s{s}"

    def score(k, st, tool, s=None, orig=None):
        ids = {i for i in valid[k] if orig is None or origin[(k, i)] == orig}
        return len(kills[(k, suite(st, tool, s))] & ids), len(ids)

    md.append("## 15.A Solving against value reuse on our 14 libraries (TestGen, RandPre, RandPre-pool)\n")
    md.append("Same information for every tool: the library's `.spec`, its adapter (`libraries/<key>/Helper.java`, the "
              "library itself) and the same test strings. Three string sets per library: **short** (the checked-in "
              "string the mutation experiments were run with, `git show d697f30^:specs/<Lib>.tests`), **long** (the "
              "24-call string in `specs/<Lib>.tests`; 23 for ticketservice) and **family** (the 260 generated strings "
              "of `paper_mutation.md` part 9, `git f38b36b:genatc-mutation/operator-suites/teststrings/<key>/`; stack "
              "and queue were deleted from the working tree later). TestGen: one run, each string alone "
              "(`LibEval`, which only calls `GenatcMain.generate`). RandPre (`fair/src/.../RandPre.java`, unchanged): "
              "random values in the solver's domain, the first draw whose precondition holds on the real state is "
              "kept; **-pool**: with probability ½ a value seen earlier in the same string; budget 1000 draws per "
              "call, or (**timed**) the wall time TestGen took for that string in this run. Seeds 1–10. Tests are "
              "TestGen's JUnit form (PRE and POST assertions), scored natively as in `genatc-mutation` "
              "(`MutationRunner`'s rule: a failing PRE or POST assertion, an exception or a timeout kills) on the "
              "hand-written (`genatc-mutation/mutations/`) and generated (`genatc-mutation/operator-suites/`) "
              "mutants. A test that fails on the correct library (twice) is dropped before scoring.\n")
    missing_score = [k for k in LIBS if k not in have_score]
    if missing_score:
        md.append(f"**Not scored (no mutation run):** {', '.join(missing_score)}.\n")
    present_variants = [(t, l) for t, l in VARIANTS if any(kk[2] == t for kk in rp)]
    missing_v = [l for t, l in VARIANTS if (t, l) not in present_variants]
    if missing_v:
        md.append(f"**Not run:** {', '.join(missing_v)}.\n")

    # A1 completion per library and set
    md.append("### A1. Completion: strings that gave a test (not rejected)\n")
    md.append("A string is completed when it gives a **valid** test: generated, and passing on the correct library "
              "(both baseline runs). TestGen: valid / strings, and separately the strings TestGen *generated* whose "
              "test fails on the correct library: genCTC returns a string with no input unchanged, without running "
              "SPF, so an out-of-order call (`pop` on an empty stack) becomes a test whose PRE assertion fails "
              "(`paper_mutation.md`'s \"failed\" column). RandPre checks every precondition on the real state, so it "
              "rejects those strings instead. RandPre variants: median (min–max) over the 10 seeds of valid / "
              "strings. The family has 260 strings per library. Source: `fair/enase.A.generation.tsv`.\n")
    head = ["Library", "Set", "TestGen", "TestGen: generated, fails on correct"] + [l for _, l in present_variants]
    md.append("| " + " | ".join(head) + " |")
    md.append("|" + " --- |" * len(head))
    a1 = []
    for k in LIBS:
        for st in SETS:
            g, n = comp(k, st, "testgen")
            if not n:
                continue
            nbad = sum(1 for c in tg_ix[(k, st)] if c[5] == "GENERATED_FAILS_ON_CORRECT")
            cells = [k, st, f"{g}/{n}", str(nbad)]
            row = [k, st, g, n, nbad]
            for t, _ in present_variants:
                xs = [comp(k, st, t, s)[0] for s in SEEDS if comp(k, st, t, s)[1]]
                cells.append(mmm(xs) + f"/{n}" if xs else "–")
                row.append(",".join(map(str, xs)))
            md.append("| " + " | ".join(cells) + " |")
            a1.append(row)
    write_tsv(os.path.join(FAIR, "enase.A1.completion.tsv"),
              ["library", "set", "testgen_valid", "strings", "testgen_generated_fails_on_correct"] + [f"{t}_valid_per_seed" for t, _ in present_variants], a1)

    # rejection points: where RandPre rejects strings TestGen generates
    md.append("\n### A2. Where the random variants reject strings TestGen completes\n")
    md.append("For each library: strings (short + long + family) that TestGen generated but the variant rejected in "
              "at least one seed, and the precondition clause of the call where it stopped (the first false clause "
              "of that call is not logged by RandPre, so the operation's precondition is shown, from the monitor's `contracts.tsv`, "
              "without `x != null` clauses). All rejections are REJECTED (no draw met the precondition within the "
              "budget) unless marked LIBRARY_EXCEPTION. Also the reverse: "
              "strings TestGen rejected but the variant generated (TestGen rejects a string only when SPF finds no "
              "solution, so this should be empty).\n")
    md.append("| Library | Variant | TestGen yes, variant no (string-seeds) | Blocking calls (count) | TestGen no, variant yes |")
    md.append("| --- | --- | --- | --- | --- |")
    a2 = []
    for k in LIBS:
        for t, l in present_variants:
            lost, blk, gained = 0, defaultdict(int), 0
            for (kk, st, tt, sd, name), r in rp.items():
                if kk != k or tt != t:
                    continue
                c = tg_rows.get((k, st, name))
                if not c:
                    continue
                if c[5] == "GENERATED" and r["status"] != "GENERATED":
                    lost += 1
                    blk[r["status"] + " " + re.sub(r"^\d+:", "", r["at_call"].split(" ")[0])] += 1
                if c[5] != "GENERATED" and r["status"] == "GENERATED":
                    gained += 1
            if lost or gained:
                pre = defaultdict(list)
                cf = os.path.join(LW, k, "monitor", "src", "contracts.tsv")
                for r in tsv(cf):
                    if r["kind"] == "PRE" and not re.fullmatch(r"\w+ != null", r["clause"].strip()):
                        pre[r["op"]].append(r["clause"])

                def shape(x):
                    op = x.split(" ")[-1]
                    return f"{op} [{' && '.join(pre.get(op, [])) or '—'}]"
                b = ", ".join(f"{shape(x)} ({n})" for x, n in sorted(blk.items(), key=lambda z: -z[1]))
                md.append(f"| {k} | {l} | {lost} | {b} | {gained} |")
            a2.append([k, t, lost, ";".join(f"{x}={n}" for x, n in blk.items()), gained])
    write_tsv(os.path.join(FAIR, "enase.A2.rejections.tsv"),
              ["library", "variant", "testgen_yes_variant_no", "blocking", "testgen_no_variant_yes"], a2)

    # A3 depth and time
    md.append("\n### A3. Valid depth and generation time per string\n")
    md.append("Depth: calls in each kept test (= the string's length, since a string is kept whole or rejected); "
              "here the median and the total number of valid calls over the kept tests. Time: median ms per string "
              "(TestGen: wall time of `GenatcMain.generate`, monotonic clock; RandPre: its own `ms`). "
              "Seeded: median over seeds of the per-seed value.\n")
    head = ["Library", "Set", "TestGen depth (total)", "TestGen ms"]
    for _, l in present_variants:
        head += [f"{l} depth (total)", f"{l} ms"]
    md.append("| " + " | ".join(head) + " |")
    md.append("|" + " --- |" * len(head))
    a3 = []
    for k in LIBS:
        for st in SETS:
            d = depths(k, st, "testgen")
            tm = times(k, st, "testgen")
            if not tm:
                continue
            cells = [k, st, f"{med(d) if d else 0} ({sum(d)})", str(med(tm))]
            row = [k, st, med(d) if d else 0, sum(d), med(tm)]
            for t, _ in present_variants:
                ds = [depths(k, st, t, s) for s in SEEDS if comp(k, st, t, s)[1]]
                ts = [times(k, st, t, s) for s in SEEDS if comp(k, st, t, s)[1]]
                if not ds:
                    cells += ["–", "–"]
                    row += ["", "", ""]
                    continue
                cells.append(f"{med([med(x) if x else 0 for x in ds])} ({med([sum(x) for x in ds])})")
                cells.append(str(med([med(x) for x in ts if x])))
                row += [med([med(x) if x else 0 for x in ds]), med([sum(x) for x in ds]), med([med(x) for x in ts if x])]
            md.append("| " + " | ".join(cells) + " |")
            a3.append(row)
    write_tsv(os.path.join(FAIR, "enase.A3.depth-time.tsv"),
              ["library", "set", "testgen_depth_median", "testgen_valid_calls", "testgen_ms_median"]
              + sum([[f"{t}_depth_median", f"{t}_valid_calls", f"{t}_ms_median"] for t, _ in present_variants], []), a3)

    # A4 mutation scores
    md.append("\n### A4. Mutation score (hand-written + generated mutants)\n")
    md.append("Killed / valid mutants (a mutant that does not apply or compile is left out, for every tool alike). "
              "Seeded: median (min–max) over the 10 seeds. A12 = Vargha–Delaney of TestGen's one run against the 10 "
              "seeds (> 0.5: TestGen kills more). Source: `fair/enase.A.mutants.tsv` (one row per mutant and suite).\n")
    for st in SETS:
        md.append(f"\n**{st} strings**\n")
        head = ["Library", "Mutants", "TestGen"]
        for _, l in present_variants:
            head += [l, f"A12 vs {l}"]
        md.append("| " + " | ".join(head) + " |")
        md.append("|" + " --- |" * len(head))
        totals = {"testgen": 0}
        tot_seed = defaultdict(lambda: defaultdict(int))
        n_tot = 0
        for k in LIBS:
            if k not in have_score:
                continue
            x, n = score(k, st, "testgen")
            n_tot += n
            totals["testgen"] += x
            cells = [k, str(n), f"{x} = {pct(x, n)}"]
            for t, _ in present_variants:
                ys = [score(k, st, t, s)[0] for s in SEEDS if (k, suite(st, t, s)) in base]
                for s in SEEDS:
                    if (k, suite(st, t, s)) in base:
                        tot_seed[t][s] += score(k, st, t, s)[0]
                cells += [mmm(ys) if ys else "–", a12s(x, ys) if ys else "–"]
            md.append("| " + " | ".join(cells) + " |")
        cells = ["**all**", str(n_tot), f"{totals['testgen']} = {pct(totals['testgen'], n_tot)}"]
        for t, _ in present_variants:
            ys = list(tot_seed[t].values())
            cells += [mmm(ys) + (f" = {pct(med(ys), n_tot)}" if ys else "") if ys else "–", a12s(totals["testgen"], ys) if ys else "–"]
        md.append("| " + " | ".join(cells) + " |")

    # A12 on completion and depth, overall per library (all sets)
    md.append("\n### A5. A12 of TestGen against each variant (completion and valid calls, all three sets)\n")
    md.append("Per library: completion = generated strings out of 262 (short + long + family); valid calls = total "
              "calls over the kept tests. TestGen's one run against the 10 seeds. Overall: the sums over the 14 "
              "libraries per seed.\n")
    head = ["Library"] + sum([[f"{l}: completion A12", f"{l}: calls A12"] for _, l in present_variants], [])
    md.append("| " + " | ".join(head) + " |")
    md.append("|" + " --- |" * len(head))
    a5 = []
    over_tg = [0, 0]
    over = defaultdict(lambda: defaultdict(lambda: [0, 0]))
    for k in LIBS:
        tg_g = sum(comp(k, st, "testgen")[0] for st in SETS)
        tg_d = sum(sum(depths(k, st, "testgen")) for st in SETS)
        if not sum(comp(k, st, "testgen")[1] for st in SETS):
            continue
        over_tg[0] += tg_g
        over_tg[1] += tg_d
        cells = [k]
        for t, _ in present_variants:
            gs, dd = [], []
            for s in SEEDS:
                if not all(comp(k, st, t, s)[1] for st in SETS):
                    continue
                g = sum(comp(k, st, t, s)[0] for st in SETS)
                d = sum(sum(depths(k, st, t, s)) for st in SETS)
                gs.append(g)
                dd.append(d)
                over[t][s][0] += g
                over[t][s][1] += d
            cells += [a12s(tg_g, gs) if gs else "–", a12s(tg_d, dd) if dd else "–"]
            a5.append([k, t, tg_g, ",".join(map(str, gs)), tg_d, ",".join(map(str, dd))])
        md.append("| " + " | ".join(cells) + " |")
    cells = ["**all**"]
    for t, _ in present_variants:
        gs = [v[0] for v in over[t].values()]
        dd = [v[1] for v in over[t].values()]
        cells += [a12s(over_tg[0], gs) if gs else "–", a12s(over_tg[1], dd) if dd else "–"]
    md.append("| " + " | ".join(cells) + " |")
    write_tsv(os.path.join(FAIR, "enase.A5.a12.tsv"),
              ["library", "variant", "testgen_generated", "variant_generated_per_seed", "testgen_valid_calls",
               "variant_valid_calls_per_seed"], a5)
    md.append("\nFiles: `fair/enase.A*.tsv`.\n")


# ─────────────────────────────────────────────────────────────────────────────
# Part D: timing breakdown (fair/partD.sh)
# ─────────────────────────────────────────────────────────────────────────────

PD = os.path.join(MUT_WORK, "fair", "partD")
JFR = os.path.join(os.environ.get("JAVA11_HOME", "/usr/lib/jvm/java-11-openjdk-amd64"), "bin", "jfr")


def string_dirs(mode):
    """(library, string label, calls) -> spf-work dir, for every string run in this mode."""
    out = {}
    base = os.path.join(PD, mode, "depth")
    if os.path.isdir(base):
        for k in os.listdir(base):
            rd = os.path.join(base, k, "run" + mode)
            for p in os.listdir(rd) if os.path.isdir(rd) else []:
                out[(k, "prefix", int(p[1:]))] = os.path.join(rd, p, "out", "spf-work")
    base = os.path.join(PD, mode, "coll")
    if os.path.isdir(base):
        for sc in os.listdir(base):
            rd = os.path.join(base, sc, "run" + mode)
            for name in os.listdir(rd) if os.path.isdir(rd) else []:
                lib, n = sc.rsplit("-", 1)
                out[(lib, "size", int(n))] = os.path.join(rd, name, "out", "spf-work")
    return out


def round_times(spf_work):
    """per round: (k, t_src, t_classes, t_jpf, t_end) in ns (file mtimes TestGen's engine leaves)."""
    rs = []
    if not os.path.isdir(spf_work):
        return rs
    for d in os.listdir(spf_work):
        m = re.match(r"round(\d+)$", d)
        if not m:
            continue
        p = os.path.join(spf_work, d)
        srcs, cls = [], []
        for root, _, files in os.walk(os.path.join(p, "src")):
            srcs += [os.stat(os.path.join(root, f)).st_mtime_ns for f in files]
        for root, _, files in os.walk(os.path.join(p, "classes")):
            cls += [os.stat(os.path.join(root, f)).st_mtime_ns for f in files]
        jpf = os.path.join(p, "run.jpf")
        con = os.path.join(p, "spf-console.log")
        if not (srcs and cls and os.path.exists(jpf) and os.path.exists(con)):
            continue
        rs.append((int(m.group(1)), max(srcs), max(cls), os.stat(jpf).st_mtime_ns, os.stat(con).st_mtime_ns))
    return sorted(rs)


def jfr_child_summary(path):
    """One SPF process's JFR file -> (jvm start ns, {category: samples}, first/last search sample ns)."""
    import json
    from datetime import datetime, timezone
    txt = subprocess.run([JFR, "print", "--json", "--events", "jdk.ExecutionSample,jdk.NativeMethodSample,jdk.JVMInformation",
                          path], capture_output=True, text=True).stdout
    d = json.loads(txt)

    def ns(s):
        s = s.rstrip("Z")
        main, _, frac = s.partition(".")
        t = datetime.strptime(main, "%Y-%m-%dT%H:%M:%S").replace(tzinfo=timezone.utc).timestamp()
        return int(t) * 10**9 + int((frac + "000000000")[:9])

    cnt = defaultdict(int)
    start, child, s0, s1 = None, False, None, None
    for e in d["recording"]["events"]:
        v = e["values"]
        if e["type"] == "jdk.JVMInformation":
            start = ns(v["jvmStartTime"])
            child = "RunJPF.jar" in (v.get("javaArguments") or "")
            continue
        st = v.get("stackTrace")
        if not st:
            continue
        fr = [(f["method"]["type"]["name"], f["method"]["name"]) for f in st["frames"]]
        if any(t.startswith("jdk/jfr/") for t, _ in fr):
            continue
        search = any(t.startswith("gov/nasa/jpf/search/") and m == "search" for t, m in fr)
        if not search:
            cat = "startup"
        elif any(t.startswith("com/microsoft/z3/") and ("Check" in m or m == "check") for t, m in fr):
            cat = "solving"
        elif any(t.startswith("com/microsoft/z3/") or t.startswith("gov/nasa/jpf/symbc/numeric/") for t, _ in fr):
            cat = "encoding"
        else:
            cat = "execution"
        cnt[cat] += 1
        if search:
            t = ns(v["startTime"])
            s0 = t if s0 is None else min(s0, t)
            s1 = t if s1 is None else max(s1, t)
    return start, child, dict(cnt), s0, s1


def part_d(md):
    rows = {m: tsv(os.path.join(PD, f"{m}.rows.tsv")) for m in ("plain", "jfr")}
    if not rows["plain"]:
        md.append("## 15.D Timing breakdown\n\n**Not run** (no `partD` rows).\n")
        return
    # JFR summaries, cached
    cache = os.path.join(PD, "jfr-children.tsv")
    summ = {}
    if os.path.exists(cache):
        for r in tsv(cache):
            summ[r["file"]] = (int(r["start"]), r["child"] == "1", {c: int(r[c]) for c in ("startup", "execution", "encoding", "solving")},
                               int(r["s0"]) if r["s0"] else None, int(r["s1"]) if r["s1"] else None)
    for w in sorted(os.listdir(os.path.join(PD, "root"))):
        if not w.startswith("w-jfr-"):
            continue
        for f in os.listdir(os.path.join(PD, "root", w)):
            p = os.path.join(PD, "root", w, f)
            if f.endswith(".jfr") and p not in summ:
                summ[p] = jfr_child_summary(p)
    write_tsv(cache, ["file", "start", "child", "startup", "execution", "encoding", "solving", "s0", "s1"],
              [[p, s[0], int(s[1]), s[2].get("startup", 0), s[2].get("execution", 0), s[2].get("encoding", 0),
                s[2].get("solving", 0), s[3] or "", s[4] or ""] for p, s in summ.items()])
    children = sorted((s[0], s) for s in summ.values() if s[1] and s[0])

    def key_of(r):
        if "@" in r["string"]:
            return (r["library"], "prefix", int(r["calls"]))
        lib, n = r["library"].rsplit("-", 1)
        return (lib, "size", int(n))

    def per_string(mode):
        dirs = string_dirs(mode)
        out = {}
        for r in rows[mode]:
            k = key_of(r)
            rs = round_times(dirs.get(k, ""))
            comp = sum(c - s for _, s, c, _, _ in rs) / 1e6
            spf = sum(e - j for _, _, _, j, e in rs) / 1e6
            out[k] = {"total": int(r["total_ms"]), "rounds": len(rs), "compile": comp, "spf": spf, "status": r["status"],
                      "rt": rs}
        return out

    plain, jf = per_string("plain"), per_string("jfr")
    # attach JFR children to the jfr run's rounds (nearest run.jpf write before the JVM's start)
    starts = sorted((j, k) for k, v in jf.items() for (_, _, _, j, _) in v["rt"])
    split = defaultdict(lambda: defaultdict(float))   # string -> category -> samples ; plus search ms
    import bisect
    keys_j = [s for s, _ in starts]
    for st, s in children:
        i = bisect.bisect_right(keys_j, st) - 1
        if i < 0 or st - keys_j[i] > 5 * 10**9:
            continue
        k = starts[i][1]
        for c, n in s[2].items():
            split[k][c] += n
        if s[3] is not None:
            split[k]["search_ms"] += (s[4] - s[3]) / 1e6
        split[k]["children"] += 1

    def brk(k):
        p = plain.get(k)
        if not p:
            return None
        s = split.get(k, {})
        insearch = s.get("execution", 0) + s.get("encoding", 0) + s.get("solving", 0)
        search_ms = min(s.get("search_ms", 0.0), p["spf"])
        startup = p["spf"] - search_ms
        f = (lambda c: search_ms * s.get(c, 0) / insearch) if insearch else (lambda c: 0.0)
        return {"total": p["total"], "rounds": p["rounds"], "compile": p["compile"], "spf": p["spf"],
                "startup": startup, "execution": f("execution"), "encoding": f("encoding"), "solving": f("solving"),
                "other": p["total"] - p["compile"] - p["spf"], "samples": int(insearch), "children": int(s.get("children", 0)),
                "status": p["status"]}

    out_rows = []
    md.append("## 15.D Where TestGen's generation time goes\n")
    md.append("`fair/partD.sh` (TestGen not changed, no timing line added): each string generated alone through "
              "`FairTiming`, twice. **Plain run** (no instrumentation) gives the times: per genCTC round, from the file "
              "timestamps TestGen's SPF engine already leaves in `spf-work/round<k>/`, **driver compile** = driver "
              "source written → last class file written (javac inside TestGen's JVM), **SPF process** = `run.jpf` "
              "written (just before the process starts) → last write of `spf-console.log`; **other** = the string's "
              "total (`GenatcMain.generate`, monotonic clock) minus both (TestGen's own work between rounds: IR, "
              "rewriting, reading the paths, printing). **JFR run** (JDK Flight Recorder in every JVM through "
              "`JAVA_TOOL_OPTIONS`) splits the SPF process: samples whose stack is inside JPF's `Search.search` are the "
              "search, the rest is **start-up** (JVM, JPF and SPF initialisation, class loading); inside the search, "
              "samples in z3's `check` are **solving**, other z3 or `gov.nasa.jpf.symbc.numeric` frames are "
              "**constraint encoding**, the rest is **JPF execution** (running the driver: the replay of the earlier, "
              "concrete calls and the new call). The search's duration comes from the JFR run (first to last search "
              "sample, per process); start-up = plain SPF process time − that. Sampling is every 10–20 ms, so short "
              "searches are coarse; JFR itself adds about 1.3 s to each process's start-up, which is why the "
              "start-up is taken from the plain run. Times in ms, summed over the rounds of the string.\n")
    md.append("### D1. 14 long strings, prefixes of 4–24 calls (summed over the 14 libraries)\n")
    md.append("| Prefix | Strings | Rounds | Total | Driver compile | SPF start-up | JPF execution | Encoding | Solving | Other TestGen |")
    md.append("| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |")
    for n in (4, 8, 12, 16, 20, 23, 24):
        ks = [k for k in plain if k[1] == "prefix" and k[2] == n]
        bs = [brk(k) for k in ks]
        bs = [b for b in bs if b]
        if not bs:
            continue
        S = lambda c: sum(b[c] for b in bs)
        tot = S("total")
        cell = lambda c: f"{S(c):.0f} ({100 * S(c) / tot:.0f}%)"
        md.append(f"| {n} | {len(bs)} | {S('rounds')} | {tot:.0f} | {cell('compile')} | {cell('startup')} | "
                  f"{cell('execution')} | {cell('encoding')} | {cell('solving')} | {cell('other')} |")
    md.append("\nPer library and prefix: `depth_breakdown.tsv` (repository root, next to `depth_timing.tsv`).\n")
    for k in sorted(plain):
        b = brk(k)
        if b:
            out_rows.append([k[0], k[1], k[2], b["status"], b["rounds"], b["total"], round(b["compile"]), round(b["spf"]),
                             round(b["startup"]), round(b["execution"]), round(b["encoding"]), round(b["solving"]),
                             round(b["other"]), b["samples"], b["children"]])
    write_tsv(os.path.join(ROOT, "depth_breakdown.tsv"),
              ["library", "kind", "n", "status", "rounds", "total_ms", "driver_compile_ms", "spf_process_ms", "spf_startup_ms",
               "jpf_execution_ms", "encoding_ms", "solving_ms", "other_testgen_ms", "search_samples", "spf_processes_matched"],
              out_rows)
    # per round, the last round (the measured call) for the collection-size strings
    md.append("### D2. Collection size before a membership call\n")
    md.append("Strings written for this run only (not in `specs/`): **bst-N** = insert ×N, contains ×(50−N), delete "
              "(51 calls; `delete` requires `Keys.contains(key)`); **taskqueue-N** = submit ×N, getResult, cancelTask "
              "(`Tasks.containsKey(taskId)`). TestGen chooses a membership argument from the members the real "
              "collection holds at that point, so the candidates grow with N. Last round = the genCTC round of the "
              "string's last call (its SPF process, plain run). (Hashmap, set and graph keys come from the 3-value "
              "pool plus the members, so those collections never exceed 3 distinct keys; they are not used here.)\n")
    md.append("| String | Status | Rounds | Total | Last round: SPF process | Last round: driver compile | Search samples (JFR, whole string) | of which solving + encoding |")
    md.append("| --- | --- | --- | --- | --- | --- | --- | --- |")
    for k in sorted(k for k in plain if k[1] == "size"):
        p = plain[k]
        last = p["rt"][-1] if p["rt"] else None
        s = split.get(k, {})
        ins = s.get("execution", 0) + s.get("encoding", 0) + s.get("solving", 0)
        md.append(f"| {k[0]}-{k[2]} | {p['status']} | {p['rounds']} | {p['total']} | "
                  f"{(last[4] - last[3]) / 1e6:.0f} | {(last[2] - last[1]) / 1e6:.0f} | {int(ins)} | "
                  f"{int(s.get('encoding', 0) + s.get('solving', 0))} |" if last else f"| {k[0]}-{k[2]} | {p['status']} | – | | | | | |")
    md.append("\nPlain and JFR rows: `$MUT_WORK/fair/partD/{plain,jfr}.rows.tsv`; summary in `depth_breakdown.tsv` "
              "(kind `size`).\n")


# ─────────────────────────────────────────────────────────────────────────────

def main():
    md = [MARKER, "", "# ENASE extra evaluations", "",
          "Appended by `fair/enase.py`; commands in [RUNS.md](RUNS.md). Nothing in TestGen, the specs, the adapters, "
          "the test strings or the mutant samples was changed. Part B (jqwik) was not run.", ""]
    part_a(md)
    md.append("## 15.C Per-bug and per-run accounting (same-oracle setting)\n")
    part_c_bugs(md)
    part_c(md)
    if "--no-d" not in sys.argv:
        part_d(md)
    text = "\n".join(md) + "\n"
    with open(os.path.join(FAIR, "enase.md"), "w", encoding="utf-8") as f:
        f.write(text)
    if "--append" in sys.argv:
        rep = os.path.join(FAIR, "REPORT.md")
        old = open(rep, encoding="utf-8").read()
        if MARKER in old:
            old = old[:old.index(MARKER)].rstrip("\n") + "\n"
        with open(rep, "w", encoding="utf-8") as f:
            f.write(old + "\n" + text)
    print("wrote fair/enase.md" + (" and appended it to REPORT.md" if "--append" in sys.argv else ""))


if __name__ == "__main__":
    main()
