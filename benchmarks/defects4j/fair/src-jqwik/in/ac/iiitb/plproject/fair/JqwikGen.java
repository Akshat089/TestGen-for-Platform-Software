package in.ac.iiitb.plproject.fair;

import in.ac.iiitb.plproject.ir.CallBlock;
import in.ac.iiitb.plproject.ir.IrBuilder;
import in.ac.iiitb.plproject.ir.ParamSlot;
import in.ac.iiitb.plproject.ir.TestPlan;
import in.ac.iiitb.plproject.parser.SpecToAstConverter;
import in.ac.iiitb.plproject.parser.ast.JmlSpecAst;
import in.ac.iiitb.plproject.parser.ast.TestStringAst;
import net.jqwik.api.Arbitraries;
import net.jqwik.api.Arbitrary;
import net.jqwik.api.Combinators;
import net.jqwik.api.Tuple;
import net.jqwik.api.state.Action;
import net.jqwik.api.state.ActionChain;
import net.jqwik.api.state.ActionChainArbitrary;
import net.jqwik.api.state.Transformer;

import javax.tools.JavaCompiler;
import javax.tools.ToolProvider;
import java.io.ByteArrayOutputStream;
import java.lang.reflect.InvocationTargetException;
import java.lang.reflect.Method;
import java.net.URL;
import java.net.URLClassLoader;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.Paths;
import java.util.ArrayList;
import java.util.Collections;
import java.util.HashMap;
import java.util.LinkedHashMap;
import java.util.LinkedHashSet;
import java.util.List;
import java.util.Map;
import java.util.Set;

/**
 * Part B (ENASE evaluation): a stateful property-based baseline with jqwik's {@code ActionChain}, on the same
 * adapter and the same contract as the same-oracle run (fair/README.md).
 *
 * <p>One generic scheme for every class, nothing tuned per class:
 * <ul>
 *   <li>one {@link Action.Dependent} per operation of the {@code .spec}; the call goes to the monitored adapter
 *       ({@code Helper} on the classpath, the fixed version);</li>
 *   <li>its precondition is the monitor's own Java for the operation's PRE clauses ({@code contracts.tsv}, compiled
 *       by {@link RandPre#compileChecks}: the same clauses, in order, translated mechanically by MonitorGen). An
 *       operation without arguments uses it as jqwik's action precondition; for one with arguments the arguments
 *       are drawn first and the call is skipped (not made, not recorded) when the PRE is false for them;</li>
 *   <li>arguments: int in [-1000, 1000] and String {@code "s"+k}, k in [-1000, 1000] (the solver's range, as
 *       RandPre), boolean; with weight 1:1, a value of the same type seen earlier in the same chain (arguments of
 *       earlier calls and their non-null int/String/boolean results, as RandPre-pool), when there is one;</li>
 *   <li>a call that throws ends the chain; it is not recorded (on the fixed version it would be a false alarm);</li>
 *   <li>at most 24 transformations per chain (the long strings' depth), jqwik's default 1000 tries, seed fixed,
 *       shrinking off, and a wall-clock budget: after it, the remaining tries do nothing.</li>
 * </ul>
 * Every chain's executed calls become one JUnit 4 test ({@code Helper.reset()} then the calls with their values,
 * no assertion: the monitor is the oracle); identical tests are written once.
 *
 * <pre>
 *   JqwikGen spec=.. contracts=monitor-src/contracts.tsv monitorHelper=monitor-src/.../Helper.java seed=N
 *            budgetMs=N out=DIR [tries=1000] [maxActions=24]
 * </pre>
 * Classpath: the monitored adapter and the fixed classes first, then fairmon, the tools, TestGen and the jqwik jars.
 */
public final class JqwikGen {

    static final String PKG = "in.ac.iiitb.plproject.atc.generated";

    /** The state of one chain: the calls made so far (Java statements) and the values seen. */
    public static final class St {
        final List<String> stmts = new ArrayList<String>();
        final Map<String, List<Object>> seen = new HashMap<String, List<Object>>();
        final Map<String, Set<Object>> seenSet = new HashMap<String, Set<Object>>();
        boolean dead;
        @Override public String toString() { return stmts.size() + " calls"; }
    }

    static final class Op {
        String name; Method call, pre; List<String> types = new ArrayList<String>();
    }

    static Class<?> helper;
    static Method reset;
    static final List<Op> OPS = new ArrayList<Op>();
    static long deadline;
    static int maxActions = 24;
    static final Set<String> tests = new LinkedHashSet<String>();
    static long tries, triesRun, calls, skippedPre, threw, disagree;
    static final Map<String, Integer> threwBy = new LinkedHashMap<String, Integer>();

    public static void main(String[] argv) throws Exception {
        Map<String, String> a = new HashMap<String, String>();
        for (String s : argv) { int i = s.indexOf('='); a.put(s.substring(0, i), s.substring(i + 1)); }
        String specPath = a.get("spec");
        long seed = Long.parseLong(a.get("seed"));
        long budgetMs = Long.parseLong(a.get("budgetMs"));
        int triesN = Integer.parseInt(a.getOrDefault("tries", "1000"));
        maxActions = Integer.parseInt(a.getOrDefault("maxActions", "24"));
        Path out = Paths.get(a.get("out"));
        Files.createDirectories(out);

        JmlSpecAst spec = SpecToAstConverter.convertSpecToAst(RandPre.read(specPath), specPath);
        helper = Class.forName(PKG + ".Helper");
        reset = helper.getMethod("reset");
        Class<?> checks = RandPre.compileChecks(spec, specPath, Paths.get(a.get("contracts")),
                Paths.get(a.get("monitorHelper")), out.resolve("checks"));
        Set<String> names = new LinkedHashSet<String>();
        for (in.ac.iiitb.plproject.parser.ast.JmlFunctionSpec fn : spec.getSpecs()) names.add(fn.getName());
        for (String n : names) {
            TestPlan one = IrBuilder.build(spec, new TestStringAst("jqwik_" + n, Collections.singletonList(n)), specPath, "jqwik");
            CallBlock b = one.getCallBlocks().get(0);
            Op op = new Op();
            op.name = n;
            for (ParamSlot p : b.getParams()) op.types.add(p.getType());
            op.call = RandPre.adapterMethod(helper, n, op.types.size());
            op.pre = checks.getMethod("pre_" + n, Object[].class);
            OPS.add(op);
        }

        // the property class, with this run's seed (jqwik takes the seed from the annotation)
        Path propSrc = out.resolve("prop/src/jqwikrun"), propCls = out.resolve("prop/classes");
        Files.createDirectories(propSrc);
        Files.createDirectories(propCls);
        String src = "package jqwikrun;\n\nimport net.jqwik.api.*;\nimport net.jqwik.api.state.*;\n\n"
                + "public class JqwikProp {\n"
                + "    @Property(tries = " + triesN + ", seed = \"" + seed + "\", shrinking = ShrinkingMode.OFF)\n"
                + "    void chains(@ForAll(\"chain\") ActionChain<in.ac.iiitb.plproject.fair.JqwikGen.St> chain) {\n"
                + "        in.ac.iiitb.plproject.fair.JqwikGen.runTry(chain);\n    }\n\n"
                + "    @Provide\n    Arbitrary<ActionChain<in.ac.iiitb.plproject.fair.JqwikGen.St>> chain() {\n"
                + "        return in.ac.iiitb.plproject.fair.JqwikGen.chain();\n    }\n}\n";
        Path f = propSrc.resolve("JqwikProp.java");
        Files.write(f, src.getBytes(StandardCharsets.UTF_8));
        JavaCompiler javac = ToolProvider.getSystemJavaCompiler();
        ByteArrayOutputStream err = new ByteArrayOutputStream();
        if (javac.run(null, null, err, "-nowarn", "-proc:none", "-d", propCls.toString(), "-cp",
                System.getProperty("java.class.path"), f.toString()) != 0) {
            throw new IllegalStateException("JqwikProp does not compile:\n" + err);
        }
        URLClassLoader cl = new URLClassLoader(new URL[] { propCls.toUri().toURL() }, JqwikGen.class.getClassLoader());
        Class<?> prop = cl.loadClass("jqwikrun.JqwikProp");

        long t0 = System.nanoTime();
        deadline = t0 + budgetMs * 1_000_000L;
        Thread.currentThread().setContextClassLoader(cl);
        org.junit.platform.launcher.Launcher launcher = org.junit.platform.launcher.core.LauncherFactory.create();
        org.junit.platform.launcher.listeners.SummaryGeneratingListener summary =
                new org.junit.platform.launcher.listeners.SummaryGeneratingListener();
        launcher.execute(org.junit.platform.launcher.core.LauncherDiscoveryRequestBuilder.request()
                .selectors(org.junit.platform.engine.discovery.DiscoverySelectors.selectClass(prop))
                .configurationParameter("jqwik.database", out.resolve("jqwik-database").toString())
                .build(), summary);
        long ms = (System.nanoTime() - t0) / 1_000_000L;
        java.io.StringWriter sw = new java.io.StringWriter();
        summary.getSummary().printFailuresTo(new java.io.PrintWriter(sw), 20);
        reset.invoke(null);

        // the suite: one JUnit 4 class, one test per distinct chain
        Path dir = out.resolve("src").resolve(PKG.replace('.', '/'));
        Files.createDirectories(dir);
        StringBuilder t = new StringBuilder("package " + PKG + ";\n\nimport org.junit.Test;\n\n"
                + "/** jqwik ActionChain (fair/README.md, Part B), seed " + seed + "; the contract monitor is the oracle. */\n"
                + "public class JqwikTest {\n");
        int n = 0;
        for (String body : tests) {
            t.append("\n    @Test(timeout = 2000)\n    public void chain").append(++n).append("() throws Throwable {\n")
             .append("        Helper.reset();\n").append(body).append("    }\n");
        }
        t.append("}\n");
        if (n > 0) Files.write(dir.resolve("JqwikTest.java"), t.toString().getBytes(StandardCharsets.UTF_8));
        Files.write(out.resolve("strip.txt"), "files 1 assertions_removed 0 offapi_markers 0\n".getBytes(StandardCharsets.UTF_8));
        String stats = "seed\tbudget_ms\tms\ttries\ttries_run\ttests\tcalls\tskipped_pre\tthrew\tdisagree\tthrew_by\tjqwik_failures\n"
                + seed + "\t" + budgetMs + "\t" + ms + "\t" + tries + "\t" + triesRun + "\t" + n + "\t" + calls + "\t"
                + skippedPre + "\t" + threw + "\t" + disagree + "\t" + threwBy + "\t"
                + summary.getSummary().getTotalFailureCount() + "\n";
        Files.write(out.resolve("jqwik.tsv"), stats.getBytes(StandardCharsets.UTF_8));
        System.out.print(stats);
        if (summary.getSummary().getTotalFailureCount() > 0) System.out.println(sw);
        System.exit(0);
    }

    /** One try of the property: run the chain unless the budget is used up. Never fails. */
    public static void runTry(ActionChain<St> chain) {
        tries++;
        if (System.nanoTime() > deadline) return;
        triesRun++;
        try {
            St s = chain.run();
            if (!s.stmts.isEmpty()) {
                StringBuilder b = new StringBuilder();
                for (String x : s.stmts) b.append("        ").append(x).append('\n');
                tests.add(b.toString());
            }
        } catch (Throwable t) {
            threwBy.merge("chain:" + t.getClass().getSimpleName(), 1, Integer::sum);
        }
    }

    public static ActionChainArbitrary<St> chain() {
        ActionChainArbitrary<St> c = ActionChain.startWith(() -> {
            try { reset.invoke(null); } catch (Exception e) { throw new IllegalStateException(e); }
            fairmon.FairLog.drain();
            return new St();
        });
        for (Op op : OPS) c = c.withAction(new OpAction(op));
        return c.withMaxTransformations(maxActions);
    }

    static final class OpAction implements Action.Dependent<St> {
        final Op op;
        OpAction(Op op) { this.op = op; }

        @Override public boolean precondition(St s) {
            if (s.dead) return true;   // transformer() then ends the chain
            if (!op.types.isEmpty()) return true;
            try { return op.pre.invoke(null, (Object) new Object[0]) == null; } catch (Exception e) { return false; }
        }

        @Override public Arbitrary<Transformer<St>> transformer(St s) {
            if (s.dead) return Arbitraries.just(Transformer.<St>endOfChain());
            List<Arbitrary<Object>> args = new ArrayList<Arbitrary<Object>>();
            for (String type : op.types) args.add(value(type, s));
            Arbitrary<List<Object>> all = args.isEmpty() ? Arbitraries.just(Collections.<Object>emptyList())
                    : Combinators.combine(args).as(l -> new ArrayList<Object>(l));
            return all.map(l -> Transformer.mutate(op.name + l, st -> apply(op, l.toArray(), st)));
        }
    }

    static void apply(Op op, Object[] args, St st) {
        if (st.dead) return;
        try {
            if (op.pre.invoke(null, (Object) args) != null) { skippedPre++; return; }
        } catch (Exception e) { skippedPre++; return; }
        fairmon.FairLog.drain();
        Object ret;
        try {
            ret = op.call.invoke(null, args);
        } catch (InvocationTargetException e) {
            threw++;
            threwBy.merge(op.name + ":" + e.getCause().getClass().getSimpleName(), 1, Integer::sum);
            st.dead = true;
            fairmon.FairLog.drain();
            return;
        } catch (Exception e) {
            throw new IllegalStateException(e);
        }
        for (String ev : fairmon.FairLog.drain()) if (ev.startsWith("PRE\t") || ev.startsWith("PREX\t")) disagree++;
        calls++;
        StringBuilder call = new StringBuilder("Helper.").append(op.name).append('(');
        for (int i = 0; i < args.length; i++) {
            if (i > 0) call.append(", ");
            call.append(RandPre.literal(op.types.get(i), args[i]));
            RandPre.remember(st.seen, st.seenSet, args[i]);
        }
        st.stmts.add(call.append(");").toString());
        RandPre.remember(st.seen, st.seenSet, ret);
    }

    /** The generic value scheme: the solver's domain, plus (1:1) a value of the same type seen earlier in the chain. */
    @SuppressWarnings("unchecked")
    static Arbitrary<Object> value(String type, St s) {
        String k = RandPre.kind(type);
        Arbitrary<Object> base;
        switch (k) {
            case "int": base = Arbitraries.integers().between(RandPre.MIN, RandPre.MAX).map(x -> (Object) x); break;
            case "String": base = Arbitraries.integers().between(RandPre.MIN, RandPre.MAX).map(x -> (Object) ("s" + x).intern()); break;
            default: base = Arbitraries.of(true, false).map(x -> (Object) x);
        }
        List<Object> p = s.seen.get(k);
        if (p == null || p.isEmpty()) return base;
        Arbitrary<Object> pool = Arbitraries.of(new ArrayList<Object>(p));
        return Arbitraries.frequencyOf(Tuple.of(1, base), Tuple.of(1, pool));
    }

    private JqwikGen() {}
}
