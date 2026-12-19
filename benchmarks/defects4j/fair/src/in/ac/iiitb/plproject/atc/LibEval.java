package in.ac.iiitb.plproject.atc;

import in.ac.iiitb.plproject.parser.TestStringParser;
import in.ac.iiitb.plproject.parser.ast.TestStringAst;

import java.io.File;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.Paths;
import java.util.List;

/**
 * TestGen on one of the 14 libraries, one string at a time (Part A of the ENASE evaluation, fair/README.md).
 * It only calls TestGen ({@link GenatcMain#generate}) and changes nothing in it; like {@link FairTiming} it lives in
 * TestGen's {@code atc} package only to build a {@link LibraryRegistry.Entry} with {@link LibraryRegistry#variantOf}.
 *
 * <p>Each string is generated alone, from its own one-string {@code .tests} file, so its time is its own
 * (total_ms: monotonic wall clock of {@code GenatcMain.generate}). The JUnit class of a generated string is copied
 * to {@code <out>/src/<pkg>/<Class>.java} with a unique class name (TG_<set>_<index>).
 *
 * <pre>
 *   LibEval &lt;key&gt; &lt;set&gt; &lt;tests file (one or more strings)&gt; &lt;out&gt;     (cwd: pl-platform-testing)
 * </pre>
 * Prints one row per string: ROW key set index name calls status rounds spf_runs spf_ms total_ms class detail
 */
public final class LibEval {

    public static void main(String[] args) throws Exception {
        LibraryRegistry.Entry base = LibraryRegistry.byKey(args[0]);
        String set = args[1];
        String tests = args[2];
        Path out = Paths.get(args[3]);
        List<TestStringAst> all = TestStringParser.parseAll(
                new String(Files.readAllBytes(Paths.get(tests)), StandardCharsets.UTF_8), tests);
        Path src = out.resolve("src").resolve("in/ac/iiitb/plproject/atc/generated");
        Files.createDirectories(src);
        int i = 0;
        for (TestStringAst t : all) {
            i++;
            String cls = "TG_" + set + "_" + i;
            Path dir = out.resolve("gen").resolve(cls);
            Path one = dir.resolve("one.tests");
            Files.createDirectories(dir);
            Files.write(one, ("test " + t.getName() + " {\n    sequence: " + String.join(" -> ", t.getCalls())
                    + ";\n}\n").getBytes(StandardCharsets.UTF_8));
            LibraryRegistry.Entry e = LibraryRegistry.variantOf(base, base.librarySourcePaths, one.toString(),
                    dir.resolve("out").toString());
            long t0 = System.nanoTime();
            GenatcMain.LibraryOutcome o = GenatcMain.generate(e, new File(e.outputDir), cls, false);
            long total = (System.nanoTime() - t0) / 1_000_000L;
            GenatcMain.SequenceOutcome s = o.sequences.isEmpty() ? null : o.sequences.get(0);
            String written = "-";
            if (o.junitSource != null) {
                File f = new File(GenatcMain.generatedDir(new File(e.outputDir)), cls + ".java");
                if (f.isFile()) {
                    Files.copy(f.toPath(), src.resolve(cls + ".java"), java.nio.file.StandardCopyOption.REPLACE_EXISTING);
                    written = cls;
                }
            }
            System.out.println("ROW\t" + base.key + "\t" + set + "\t" + i + "\t" + t.getName() + "\t" + t.getCalls().size()
                    + "\t" + (s == null ? o.status : s.status) + "\t" + (s == null ? 0 : s.rounds) + "\t"
                    + (s == null ? 0 : s.spfRuns) + "\t" + (s == null ? 0 : s.spfMillis) + "\t" + total + "\t" + written
                    + "\t" + (s == null || s.detail == null ? (o.detail == null ? "" : o.detail) : s.detail)
                            .replace('\t', ' ').replace('\n', ' '));
            System.out.flush();
        }
        System.exit(0);
    }

    private LibEval() {}
}
