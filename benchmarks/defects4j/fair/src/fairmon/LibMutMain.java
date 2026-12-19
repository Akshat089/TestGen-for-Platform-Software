package fairmon;

import org.junit.runner.JUnitCore;
import org.junit.runner.Request;
import org.junit.runner.Result;
import org.junit.runner.notification.Failure;

import java.io.PrintStream;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Paths;
import java.util.ArrayList;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;

/**
 * Child JVM of {@code LibMut} (Part A, the 14 libraries). Runs a plan of test methods against one library build
 * (the classpath's first entry) and prints, per suite, whether some method of it failed. The kill rule is the one of
 * genatc-mutation's {@code MutantTestMain}/{@code MutationRunner}: a test that fails a PRE or POST assertion, throws,
 * or hits JUnit's time limit kills the mutant. A suite stops at its first failing method.
 *
 * <pre>
 *   LibMutMain &lt;plan file: suite TAB class TAB method per line&gt; [suite to start from]
 *   START suite / RESULT suite PASS / RESULT suite FAIL kind test message
 *   (with "-all": every method is run and reported: TEST suite class method PASS|FAIL kind message)
 * </pre>
 */
public final class LibMutMain {

    public static void main(String[] args) throws Exception {
        boolean all = args.length > 1 && args[1].equals("-all");
        String from = !all && args.length > 1 ? args[1] : null;
        Map<String, List<String[]>> plan = new LinkedHashMap<String, List<String[]>>();
        for (String l : Files.readAllLines(Paths.get(args[0]), StandardCharsets.UTF_8)) {
            if (l.isEmpty()) continue;
            String[] f = l.split("\t");
            plan.computeIfAbsent(f[0], k -> new ArrayList<String[]>()).add(f);
        }
        PrintStream out = new PrintStream(new java.io.FileOutputStream(java.io.FileDescriptor.out), true, "UTF-8");
        // tests may print; keep the protocol on the real stdout only
        System.setOut(new PrintStream(new java.io.OutputStream() { public void write(int b) { } }));
        System.setErr(new PrintStream(new java.io.OutputStream() { public void write(int b) { } }));
        boolean started = from == null;
        for (Map.Entry<String, List<String[]>> e : plan.entrySet()) {
            if (!started) { if (e.getKey().equals(from)) started = true; else continue; }
            out.println("START\t" + e.getKey());
            String verdict = "PASS";
            for (String[] m : e.getValue()) {
                String line;
                try {
                    Class<?> cls = Class.forName(m[1]);
                    Result r = new JUnitCore().run(Request.method(cls, m[2]));
                    if (r.wasSuccessful() && r.getRunCount() > 0) line = null;
                    else if (r.getRunCount() == 0) line = "EXCEPTION\t" + m[2] + "\tno test ran";
                    else {
                        Failure f = r.getFailures().get(0);
                        Throwable t = f.getException();
                        line = kindOf(t) + "\t" + m[1].substring(m[1].lastIndexOf('.') + 1) + "#" + m[2] + "\t"
                                + oneLine(t instanceof AssertionError && t.getMessage() != null ? t.getMessage() : String.valueOf(t));
                    }
                } catch (Throwable t) {
                    line = "EXCEPTION\t" + m[2] + "\t" + oneLine(t.toString());
                }
                if (all) {
                    out.println("TEST\t" + e.getKey() + "\t" + m[1] + "\t" + m[2] + "\t" + (line == null ? "PASS" : "FAIL\t" + line));
                } else if (line != null) {
                    verdict = "FAIL\t" + line;
                    break;
                }
            }
            if (!all) out.println("RESULT\t" + e.getKey() + "\t" + verdict);
        }
        out.println("END");
        out.flush();
        Runtime.getRuntime().halt(0);
    }

    /** As genatc-mutation's MutantTestMain.kindOf. */
    static String kindOf(Throwable t) {
        if (t instanceof AssertionError && t.getMessage() != null) {
            if (t.getMessage().startsWith("PRE ")) return "PRE";
            if (t.getMessage().startsWith("POST ")) return "POST";
        }
        if (t != null && t.getClass().getName().equals("org.junit.runners.model.TestTimedOutException")) return "TIMEOUT";
        return "EXCEPTION";
    }

    static String oneLine(String s) {
        if (s == null) return "";
        s = s.replace('\t', ' ').replace('\n', ' ').replace('\r', ' ');
        return s.length() > 300 ? s.substring(0, 300) : s;
    }

    private LibMutMain() {}
}
