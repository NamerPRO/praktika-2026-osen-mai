import java.util.ArrayList;
import java.util.HashMap;
import java.util.List;
import java.util.Map;
import java.util.Random;

/**
 * Equivalence check: compares {@link JmcRecompute}'s formulas against verbatim
 * copies of the JMC source methods, over randomized inputs.
 *
 * Verbatim sources (openjdk/jmc, master):
 *   RulesToolkit.mapExp(double,double,double,double)        (used by mapExp100)
 *   RulesToolkit.leastSquareMemory(...)                     (adapted to primitive arrays)
 *   RulesToolkit.calculateBalanceScore(List<IntEntry<T>>)   (adapted to List<Integer>)
 */
public class JmcFormulaCheck {

    static int failures = 0;

    public static void main(String[] args) {
        Random rnd = new Random(20261209L);

        // ---- mapExp100 ----
        double maxMap = 0;
        double[] xs = {0.0, 1e-9, 1e-6, 0.001, 0.01, 0.0426, 0.05, 0.1, 0.5, 1.0, 2.0, 10.0};
        for (double v : xs) {
            double a = jmcMapExp100(v, 0.01);
            double b = JmcRecompute.mapExp100(v, 0.01);
            maxMap = Math.max(maxMap, Math.abs(a - b));
        }
        for (int i = 0; i < 200000; i++) {
            double v = rnd.nextDouble() * 5 - 0.5;
            double a = jmcMapExp100(v, 0.01);
            double b = JmcRecompute.mapExp100(v, 0.01);
            maxMap = Math.max(maxMap, Math.abs(a - b));
        }
        check("mapExp100", maxMap == 0.0, "max|diff|=" + maxMap);

        // reference values of the mapping
        check("mapExp100(0.01,0.01)==75", Math.abs(jmcMapExp100(0.01, 0.01) - 75) < 1e-9,
                "=" + jmcMapExp100(0.01, 0.01));
        check("mapExp100(0,0.01)==0", Math.abs(jmcMapExp100(0, 0.01)) < 1e-12, "");
        check("mapExp100(negative)==0", jmcMapExp100(-1, 0.01) == 0, "");

        // ---- leastSquareMemory ----
        double maxLs = 0;
        for (int t = 0; t < 5000; t++) {
            int n = 2 + rnd.nextInt(60);
            long[] timeSec = new long[n];
            long[] memMiB = new long[n];
            long t0 = 1_700_000_000L + rnd.nextInt(1_000_000);
            for (int i = 0; i < n; i++) {
                timeSec[i] = t0 + (long) (rnd.nextDouble() * 3000);
                memMiB[i] = (long) (rnd.nextDouble() * 500);
            }
            java.util.Arrays.sort(timeSec); // non-decreasing time, as in a recording
            double a = jmcLeastSquare(timeSec, memMiB);
            List<JmcRecompute.AfterGc> list = new ArrayList<>();
            for (int i = 0; i < n; i++) {
                JmcRecompute.AfterGc g = new JmcRecompute.AfterGc();
                g.timeSec = timeSec[i];
                g.memMiB = memMiB[i];
                list.add(g);
            }
            double b = JmcRecompute.leastSquareMemory(list);
            maxLs = Math.max(maxLs, Math.abs(a - b));
        }
        check("leastSquareMemory", maxLs == 0.0, "max|diff|=" + maxLs);

        // exact-line sanity: y = 3 + 0.25*x (x in seconds) => slope 0.25
        {
            long[] t = new long[20];
            long[] m = new long[20];
            for (int i = 0; i < 20; i++) {
                t[i] = 1_700_000_000L + i * 100L;
                m[i] = 3 + (i * 100) / 4; // 0.25 MiB/s exactly representable per 100 s
            }
            double s = JmcRecompute.leastSquareMemory(toList(t, m));
            check("leastSquare exact line 0.25 MiB/s", Math.abs(s - 0.25) < 1e-9, "=" + s);
        }

        // ---- calculateBalanceScore ----
        double maxBal = 0;
        for (int it = 0; it < 20000; it++) {
            int n = 1 + rnd.nextInt(12);
            Map<String, Integer> hist = new HashMap<>();
            List<Integer> counts = new ArrayList<>();
            for (int i = 0; i < n; i++) {
                int c = 1 + rnd.nextInt(5000);
                hist.put("c" + i, c);
                counts.add(c);
            }
            double a = jmcBalanceScore(counts);
            double b = JmcRecompute.balanceScore(hist);
            maxBal = Math.max(maxBal, Math.abs(a - b));
        }
        check("calculateBalanceScore", maxBal == 0.0, "max|diff|=" + maxBal);

        // ---- full rule score comparison for the six leaked recordings ----
        // (value-level check is done by jmc_report.py against the JSON output)

        System.out.println(failures == 0 ? "ALL CHECKS PASSED" : (failures + " CHECK(S) FAILED"));
        if (failures != 0) {
            System.exit(1);
        }
    }

    static List<JmcRecompute.AfterGc> toList(long[] t, long[] m) {
        List<JmcRecompute.AfterGc> l = new ArrayList<>();
        for (int i = 0; i < t.length; i++) {
            JmcRecompute.AfterGc g = new JmcRecompute.AfterGc();
            g.timeSec = t[i];
            g.memMiB = m[i];
            l.add(g);
        }
        return l;
    }

    static void check(String what, boolean ok, String detail) {
        System.out.println((ok ? "PASS " : "FAIL ") + what + (detail.isEmpty() ? "" : "  " + detail));
        if (!ok) {
            failures++;
        }
    }

    // ================= verbatim JMC source (arithmetic unchanged) =================

    /** RulesToolkit.mapExp100(double value, double x1) */
    static double jmcMapExp100(double value, double x1) {
        return jmcMapExp(value, 100, x1, 75);
    }

    /** RulesToolkit.mapExp(double value, double ceiling, double x1, double y1) */
    static double jmcMapExp(double value, double ceiling, double x1, double y1) {
        if (value < 0) {
            return 0;
        }
        double k = Math.log(1 - y1 / ceiling) / x1;
        return ceiling * (1 - Math.exp(k * value));
    }

    /** RulesToolkit.leastSquareMemory(...) with the JMC arithmetic, arrays instead of IItem accessors. */
    static double jmcLeastSquare(long[] timeField, long[] memField) {
        double sumX = 0;
        double sumY = 0;
        double sumX2 = 0;
        double sumXY = 0;
        double num = 0;
        double startTime = 0;
        for (int i = 0; i < timeField.length; i++) {
            long time = timeField[i];
            long mem = memField[i];
            if (num == 0) {
                startTime = time;
            }
            time -= startTime;
            sumX += time;
            sumY += mem;
            sumX2 += time * time;
            sumXY += time * mem;
            num++;
        }
        double value = (num * sumXY - sumX * sumY) / (num * sumX2 - sumX * sumX);
        return Double.isNaN(value) ? 0 : value;
    }

    /** RulesToolkit.calculateBalanceScore(List<IntEntry<T>>), values only. */
    static double jmcBalanceScore(List<Integer> values) {
        List<Integer> array = new ArrayList<>(values);
        array.sort(null);
        long totalCount = 0;
        for (int e : array) {
            totalCount += e;
        }
        double score = 0;
        for (int i = array.size() - 1; i >= 0; i--) {
            int index = array.size() - i;
            score += ((double) array.get(i)) / totalCount / index;
        }
        return score;
    }
}
