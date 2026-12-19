package in.ac.iiitb.plproject.fair;

import in.ac.iiitb.plproject.mutation.Mutant;
import in.ac.iiitb.plproject.mutation.MutantSetParser;

import javax.tools.JavaCompiler;
import javax.tools.ToolProvider;
import java.io.BufferedReader;
import java.io.File;
import java.io.InputStreamReader;
import java.lang.reflect.Method;
import java.net.URL;
import java.net.URLClassLoader;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.Paths;
import java.util.ArrayList;
import java.util.Arrays;
import java.util.Collections;
import java.util.Comparator;
import java.util.LinkedHashMap;
import java.util.LinkedHashSet;
import java.util.List;
import java.util.Map;
import java.util.Set;
import java.util.TreeMap;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;
import java.util.concurrent.TimeUnit;
import java.util.stream.Collectors;
import java.util.stream.Stream;

/**
 * Part A (ENASE evaluation): scores every generated suite of one of the 14 libraries against the same mutants
 * genatc-mutation scores TestGen on (the hand-written set in {@code genatc-mutation/mutations/<key>.mutants} and the
 * generated set in {@code genatc-mutation/operator-suites/<key>.mutants}), with the same kill rule
 * ({@code MutationRunner}): a test that fails a PRE or POST assertion, throws, or times out kills; a mutant that
 * cannot be placed or does not compile is INVALID. Tests are compiled once against the correct library and run
 * unchanged on each mutant.
 *
 * <p>Suites: {@code testgen-<set>} (LibEval's classes) and every {@code randpre*-<set>-s<seed>} folder (RandPre's
 * GeneratedATCsTest, renamed). Baseline: every method is run twice on the correct library; a method that fails
 * either time (a false alarm on the correct library) or differs between the two runs is not used.
 *
 * <pre>LibMut key workDir libraryDir handwritten.mutants generated.mutants threads junitCp childCp</pre>
 * Writes workDir/score/{baseline.tsv,rows.tsv}.
 */
public final class LibMut {

    static final String PKG = "in.ac.iiitb.plproject.atc.generated";

    public static void main(String[] a) throws Exception {
        String key = a[0];
        Path work = Paths.get(a[1]);
        Path libDir = Paths.get(a[2]);
        Path hand = Paths.get(a[3]), gen = Paths.get(a[4]);
        int threads = Integer.parseInt(a[5]);
        String junitCp = a[6], childCp = a[7];
        Path score = work.resolve("score");
        MutationIo.deleteRecursively(score);
        Path src = score.resolve("src").resolve(PKG.replace('.', '/'));
        Files.createDirectories(src);

        // ── suites ──
        Map<String, List<String>> suiteClasses = new TreeMap<String, List<String>>();
        List<Path> sources = new ArrayList<Path>();
        try (Stream<Path> dirs = Files.list(work)) {
            for (Path d : dirs.sorted().collect(Collectors.toList())) {
                String n = d.getFileName().toString();
                if (n.startsWith("testgen-")) {
                    List<String> cl = new ArrayList<String>();
                    Path s = d.resolve("src").resolve(PKG.replace('.', '/'));
                    if (Files.isDirectory(s)) {
                        try (Stream<Path> fs = Files.list(s)) {
                            for (Path f : fs.sorted().collect(Collectors.toList())) {
                                String c = f.getFileName().toString().replace(".java", "");
                                Path dst = src.resolve(f.getFileName());
                                Files.copy(f, dst);
                                sources.add(dst);
                                cl.add(PKG + "." + c);
                            }
                        }
                    }
                    suiteClasses.put(n, cl);
                } else if (n.startsWith("randpre") && Files.isRegularFile(d.resolve(".done"))) {
                    List<String> cl = new ArrayList<String>();
                    Path f = d.resolve("raw").resolve(PKG.replace('.', '/')).resolve("GeneratedATCsTest.java");
                    if (Files.isRegularFile(f)) {
                        String c = "RP_" + n.replace('-', '_');
                        String text = new String(Files.readAllBytes(f), StandardCharsets.UTF_8)
                                .replace("public class GeneratedATCsTest ", "public class " + c + " ");
                        Path dst = src.resolve(c + ".java");
                        Files.write(dst, text.getBytes(StandardCharsets.UTF_8));
                        sources.add(dst);
                        cl.add(PKG + "." + c);
                    }
                    suiteClasses.put(n, cl);
                }
            }
        }
        List<String> libSources = new ArrayList<String>();
        try (Stream<Path> fs = Files.list(libDir)) {
            for (Path f : fs.sorted().collect(Collectors.toList())) if (f.toString().endsWith(".java")) libSources.add(f.toString());
        }
        Path lib = score.resolve("lib"), tests = score.resolve("tests");
        String err = javac(lib, junitCp, libSources);
        if (err != null) throw new IllegalStateException("the correct library does not compile: " + err);
        List<String> ts = new ArrayList<String>();
        for (Path p : sources) ts.add(p.toString());
        if (!ts.isEmpty()) {
            err = javac(tests, lib + File.pathSeparator + junitCp, ts);
            if (err != null) throw new IllegalStateException("the tests do not compile: " + err);
        }

        // ── test methods, in source order of the class files (declared order) ──
        List<String[]> planAll = new ArrayList<String[]>();
        try (URLClassLoader cl = new URLClassLoader(new URL[] { tests.toUri().toURL(), lib.toUri().toURL() },
                LibMut.class.getClassLoader())) {
            for (Map.Entry<String, List<String>> e : suiteClasses.entrySet()) {
                for (String c : e.getValue()) {
                    Class<?> k = cl.loadClass(c);
                    List<String> ms = new ArrayList<String>();
                    for (Method m : k.getDeclaredMethods()) if (m.isAnnotationPresent(org.junit.Test.class)) ms.add(m.getName());
                    Collections.sort(ms);
                    for (String m : ms) planAll.add(new String[] { e.getKey(), c, m });
                }
            }
        }
        Path planAllFile = score.resolve("plan-all.tsv");
        writePlan(planAllFile, planAll);

        // ── baseline: twice on the correct library ──
        Map<String, String> r1 = runAll(lib, tests, childCp, planAllFile), r2 = runAll(lib, tests, childCp, planAllFile);
        List<String[]> kept = new ArrayList<String[]>();
        Map<String, int[]> base = new LinkedHashMap<String, int[]>();   // tests, fail_correct, flaky, kept
        for (String s : suiteClasses.keySet()) base.put(s, new int[4]);
        for (String[] m : planAll) {
            String id = m[0] + "\t" + m[1] + "\t" + m[2];
            String x = r1.get(id), y = r2.get(id);
            int[] b = base.get(m[0]);
            b[0]++;
            boolean p1 = x != null && x.equals("PASS"), p2 = y != null && y.equals("PASS");
            if (p1 && p2) { b[3]++; kept.add(m); }
            else if (!p1 && !p2) b[1]++;
            else b[2]++;
        }
        StringBuilder bt = new StringBuilder("library\tsuite\ttests\tfail_on_correct\tflaky\tkept\n");
        for (Map.Entry<String, int[]> e : base.entrySet()) {
            int[] b = e.getValue();
            bt.append(key).append('\t').append(e.getKey()).append('\t').append(b[0]).append('\t').append(b[1]).append('\t')
              .append(b[2]).append('\t').append(b[3]).append('\n');
        }
        Files.write(score.resolve("baseline.tsv"), bt.toString().getBytes(StandardCharsets.UTF_8));
        // false alarms on the correct library: which test, why (the first run's verdict)
        StringBuilder fa = new StringBuilder();
        for (String[] m : planAll) {
            String v = r1.get(m[0] + "\t" + m[1] + "\t" + m[2]);
            if (v != null && !v.equals("PASS")) fa.append(key).append('\t').append(m[0]).append('\t').append(m[1]).append('\t')
                    .append(m[2]).append('\t').append(v).append('\n');
        }
        Files.write(score.resolve("fail-on-correct.tsv"), fa.toString().getBytes(StandardCharsets.UTF_8));
        Path plan = score.resolve("plan.tsv");
        writePlan(plan, kept);
        Set<String> keptSuites = new LinkedHashSet<String>();
        for (String[] m : kept) keptSuites.add(m[0]);

        // ── mutants ──
        List<Mutant> mutants = new ArrayList<Mutant>();
        List<String> origin = new ArrayList<String>();
        for (Mutant m : MutantSetParser.parse(hand)) { mutants.add(m); origin.add("hand"); }
        for (Mutant m : MutantSetParser.parse(gen)) { mutants.add(m); origin.add("gen"); }
        ExecutorService pool = Executors.newFixedThreadPool(threads);
        List<Future<String>> fut = new ArrayList<Future<String>>();
        for (int i = 0; i < mutants.size(); i++) {
            final Mutant m = mutants.get(i);
            final String o = origin.get(i);
            final int idx = i;
            fut.add(pool.submit(() -> oneMutant(key, idx, m, o, libSources, score, tests, childCp, junitCp, plan,
                    new ArrayList<String>(suiteClasses.keySet()), keptSuites)));
        }
        StringBuilder rows = new StringBuilder("library\tmutant\torigin\toperator\tmethod\tsuite\tstatus\tkind\ttest\tdetail\n");
        int done = 0;
        for (Future<String> f : fut) {
            rows.append(f.get());
            if (++done % 50 == 0) System.out.println(key + ": " + done + "/" + mutants.size() + " mutants");
        }
        pool.shutdown();
        Files.write(score.resolve("rows.tsv"), rows.toString().getBytes(StandardCharsets.UTF_8));
        System.out.println(key + ": done, " + mutants.size() + " mutants, " + suiteClasses.size() + " suites");
        System.exit(0);
    }

    static String oneMutant(String key, int idx, Mutant m, String origin, List<String> libSources, Path score, Path tests,
                            String childCp, String junitCp, Path plan, List<String> suites, Set<String> keptSuites)
            throws Exception {
        Path box = score.resolve("m").resolve(String.valueOf(idx));
        MutationIo.deleteRecursively(box);
        Files.createDirectories(box);
        String target = m.getFile() != null ? m.getFile() : "Helper.java";
        List<String> srcs = new ArrayList<String>();
        boolean seeded = false;
        String invalid = null;
        for (String s : libSources) {
            Path p = Paths.get(s);
            String text = new String(Files.readAllBytes(p), StandardCharsets.UTF_8);
            if (p.getFileName().toString().equals(target)) {
                try { text = m.applyTo(text); seeded = true; }
                catch (Mutant.MutationNotApplicable e) { invalid = "not applicable: " + e.getMessage(); }
            }
            Path c = box.resolve(p.getFileName());
            Files.write(c, text.getBytes(StandardCharsets.UTF_8));
            srcs.add(c.toString());
        }
        if (invalid == null && !seeded) invalid = "no library source named " + target;
        if (invalid == null) {
            String err = javac(box.resolve("classes"), junitCp, srcs);
            if (err != null) invalid = "does not compile: " + first(err);
        }
        StringBuilder out = new StringBuilder();
        String head = key + "\t" + m.getId() + "\t" + origin + "\t" + m.getOperator() + "\t" + (m.getMethod() == null ? "-" : m.getMethod());
        if (invalid != null) {
            for (String s : suites) out.append(head).append('\t').append(s).append("\tINVALID\t-\t-\t").append(clean(invalid)).append('\n');
            MutationIo.deleteRecursively(box);
            return out.toString();
        }
        Map<String, String> res = runPlan(box.resolve("classes"), tests, childCp, plan);
        for (String s : suites) {
            String r;
            if (!keptSuites.contains(s)) r = "SURVIVED\t-\t-\tno kept test";
            else {
                String v = res.get(s);
                if (v == null) r = "SURVIVED\t-\t-\tnot reported";   // should not happen
                else if (v.equals("PASS")) r = "SURVIVED\t-\t-\tpasses";
                else r = "KILLED\t" + v.substring("FAIL\t".length());
            }
            out.append(head).append('\t').append(s).append('\t').append(r).append('\n');
        }
        MutationIo.deleteRecursively(box);
        return out.toString();
    }

    /** Per suite: PASS or FAIL TAB kind TAB test TAB message. Restarts after a JVM the watchdog killed. */
    static Map<String, String> runPlan(Path lib, Path tests, String childCp, Path plan) throws Exception {
        Map<String, String> res = new LinkedHashMap<String, String>();
        String from = null;
        List<String> order = new ArrayList<String>();
        for (String l : Files.readAllLines(plan, StandardCharsets.UTF_8)) {
            String s = l.split("\t")[0];
            if (order.isEmpty() || !order.get(order.size() - 1).equals(s)) order.add(s);
        }
        while (true) {
            List<String> args = new ArrayList<String>(Arrays.asList(plan.toString()));
            if (from != null) args.add(from);
            Child c = child(lib, tests, childCp, args, 90);
            String started = null;
            for (String l : c.lines) {
                String[] f = l.split("\t", 3);
                if (f[0].equals("START")) started = f[1];
                else if (f[0].equals("RESULT")) { res.put(f[1], f[2]); started = null; }
            }
            if (c.ended) return res;
            if (started == null) {   // killed before the first START (should not happen): everything left times out
                for (String s : order) if (!res.containsKey(s)) { started = s; break; }
                if (started == null) return res;
            }
            res.put(started, "FAIL\tTIMEOUT\t-\tthe test JVM was killed after 90 s");
            int i = order.indexOf(started);
            if (i + 1 >= order.size()) return res;
            from = order.get(i + 1);
        }
    }

    /** Baseline: every method; id -> PASS or FAIL ... */
    static Map<String, String> runAll(Path lib, Path tests, String childCp, Path plan) throws Exception {
        Child c = child(lib, tests, childCp, Arrays.asList(plan.toString(), "-all"), 1800);
        if (!c.ended) throw new IllegalStateException("the baseline run on the correct library did not finish");
        Map<String, String> r = new LinkedHashMap<String, String>();
        for (String l : c.lines) {
            if (!l.startsWith("TEST\t")) continue;
            String[] f = l.split("\t", 5);
            r.put(f[1] + "\t" + f[2] + "\t" + f[3], f[4]);
        }
        return r;
    }

    static final class Child { List<String> lines = new ArrayList<String>(); boolean ended; }

    static Child child(Path lib, Path tests, String childCp, List<String> args, int seconds) throws Exception {
        String javaBin = System.getProperty("java.home") + File.separator + "bin" + File.separator + "java";
        List<String> cmd = new ArrayList<String>(Arrays.asList(javaBin, "-Xmx256m", "-XX:+UseSerialGC",
                "-XX:TieredStopAtLevel=1", "-Djava.awt.headless=true", "-cp",
                lib + File.pathSeparator + tests + File.pathSeparator + childCp, "fairmon.LibMutMain"));
        cmd.addAll(args);
        ProcessBuilder pb = new ProcessBuilder(cmd);
        pb.redirectErrorStream(true);
        Process p = pb.start();
        Child c = new Child();
        Thread t = new Thread(() -> {
            try (BufferedReader r = new BufferedReader(new InputStreamReader(p.getInputStream(), StandardCharsets.UTF_8))) {
                String l;
                while ((l = r.readLine()) != null) synchronized (c) { c.lines.add(l); }
            } catch (Exception ignored) { }
        });
        t.start();
        boolean fin = p.waitFor(seconds, TimeUnit.SECONDS);
        if (!fin) p.destroyForcibly();
        t.join(5000);
        synchronized (c) { c.ended = fin && c.lines.contains("END"); }
        return c;
    }

    static void writePlan(Path f, List<String[]> plan) throws Exception {
        StringBuilder sb = new StringBuilder();
        for (String[] m : plan) sb.append(m[0]).append('\t').append(m[1]).append('\t').append(m[2]).append('\n');
        Files.write(f, sb.toString().getBytes(StandardCharsets.UTF_8));
    }

    static String javac(Path out, String cp, List<String> sources) throws Exception {
        Files.createDirectories(out);
        JavaCompiler jc = ToolProvider.getSystemJavaCompiler();
        List<String> args = new ArrayList<String>(Arrays.asList("-nowarn", "-proc:none", "-cp", cp, "-d", out.toString()));
        args.addAll(sources);
        java.io.ByteArrayOutputStream err = new java.io.ByteArrayOutputStream();
        int rc = jc.run(null, null, err, args.toArray(new String[0]));
        return rc == 0 ? null : err.toString("UTF-8");
    }

    static String first(String s) { int i = s.indexOf('\n'); return i < 0 ? s : s.substring(0, i); }

    static String clean(String s) { return s.replace('\t', ' ').replace('\n', ' '); }

    static final class MutationIo {
        static void deleteRecursively(Path d) throws Exception {
            if (!Files.exists(d)) return;
            try (Stream<Path> w = Files.walk(d)) {
                w.sorted(Comparator.reverseOrder()).forEach(p -> { try { Files.delete(p); } catch (Exception ignored) { } });
            }
        }
    }

    private LibMut() {}
}
