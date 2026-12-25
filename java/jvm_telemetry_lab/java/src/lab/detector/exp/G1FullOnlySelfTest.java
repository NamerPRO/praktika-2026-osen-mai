package lab.detector.exp;

import java.util.ArrayList;

import lab.detector.Bundle;
import lab.detector.G1FullOnly;
import lab.detector.Params;
import lab.detector.Warmup;

/**
 * Self-test for the two v10-A invariants (no JUnit dependency):
 *   1. strict Full-only selection (mixed/young excluded, no fallback);
 *   2. duration normalization (same bH => same S_ref for different tObs).
 */
public final class G1FullOnlySelfTest {

    private static int failures = 0;

    public static void main(String[] args) {
        strictFullOnlyMixedYoungExcluded();
        lessThanThreeFullIsInsufficientNoFallback();
        durationNormalizedScoreIsWindowInvariant();
        observedScoreIsWindowDependent();
        System.out.println(failures == 0 ? "ALL V10-A CHECKS PASSED" : failures + " CHECK(S) FAILED");
        if (failures != 0) {
            System.exit(1);
        }
    }

    static void strictFullOnlyMixedYoungExcluded() {
        Bundle b = new Bundle();
        b.gc = new ArrayList<>();
        // 5 Full points: y = 10..50 (b = 0.1 MiB/s), 512 MiB capacity.
        for (int i = 0; i < 5; i++) {
            b.gc.add(gc(i * 100.0, i, "After GC", 10 + 10 * i, 512, "G1Full"));
        }
        // Mixed/Young with huge heapUsed that must NOT enter the series.
        b.gc.add(gc(150.0, 90, "After GC", 400, 512, "G1Old"));
        b.gc.add(gc(250.0, 91, "After GC", 450, 512, "G1New"));
        b.gc.add(gc(350.0, 92, "After GC", 480, 512, "G1New"));

        G1FullOnly.Result r = G1FullOnly.compute(b, Params.defaults(), warm(0));
        check("nFull==5 (mixed/young excluded)", r.n == 5, "n=" + r.n);
        check("bH≈0.1", Math.abs(r.bH - 0.1) < 1e-9, "bH=" + r.bH);
        check("status VALID", "VALID".equals(r.status), r.status);
    }

    static void lessThanThreeFullIsInsufficientNoFallback() {
        Bundle b = new Bundle();
        b.gc = new ArrayList<>();
        // Only 2 Full, plus many Mixed/Young: v9 would fall back; v10 must not.
        b.gc.add(gc(0.0, 1, "After GC", 10, 512, "G1Full"));
        b.gc.add(gc(600.0, 2, "After GC", 70, 512, "G1Full"));
        for (int i = 0; i < 10; i++) {
            b.gc.add(gc(100.0 + i * 50, 100 + i, "After GC", 100 + i * 20, 512, "G1Old"));
        }
        G1FullOnly.Result r = G1FullOnly.compute(b, Params.defaults(), warm(0));
        check("2 Full -> INSUFFICIENT", "INSUFFICIENT".equals(r.status), r.status);
        check("no fallback (n stays 2)", r.n == 2, "n=" + r.n);
        check("label NO_SERIES_WITH_3_FULL_POINTS",
                r.labels.contains("NO_SERIES_WITH_3_FULL_POINTS"), r.labels.toString());
    }

    static void durationNormalizedScoreIsWindowInvariant() {
        Params p = Params.defaults();
        G1FullOnly.Result a = G1FullOnly.computeSeries(
                new double[]{0, 600, 1200, 1800}, new double[]{0, 60, 120, 180}, 512, p, new G1FullOnly.Result());
        G1FullOnly.Result b = G1FullOnly.computeSeries(
                new double[]{0, 300, 600, 900}, new double[]{0, 30, 60, 90}, 512, p, new G1FullOnly.Result());
        check("same bH", Math.abs(a.bH - b.bH) < 1e-12, a.bH + " vs " + b.bH);
        check("same S_ref on 1800 vs 900", Math.abs(a.sRef - b.sRef) < 1e-12, a.sRef + " vs " + b.sRef);
        check("deltaHatRef both = bH*tDurFix",
                Math.abs(a.deltaHatRef - b.deltaHatRef) < 1e-9, a.deltaHatRef + " vs " + b.deltaHatRef);
    }

    static void observedScoreIsWindowDependent() {
        Params p = Params.defaults();
        G1FullOnly.Result a = G1FullOnly.computeSeries(
                new double[]{0, 600, 1200, 1800}, new double[]{0, 60, 120, 180}, 512, p, new G1FullOnly.Result());
        G1FullOnly.Result b = G1FullOnly.computeSeries(
                new double[]{0, 300, 600, 900}, new double[]{0, 30, 60, 90}, 512, p, new G1FullOnly.Result());
        check("deltaHatObs differs (180 vs 90)",
                Math.abs(a.deltaHatObs - 180) < 1e-9 && Math.abs(b.deltaHatObs - 90) < 1e-9,
                a.deltaHatObs + " vs " + b.deltaHatObs);
    }

    static Bundle.GcEvent gc(double t, long id, String when, double used, double max, String name) {
        return new Bundle.GcEvent(t, id, when, used, Double.NaN, max, name, null, Double.NaN, Double.NaN);
    }

    static Warmup.Result warm(double tw) {
        Warmup.Result w = new Warmup.Result();
        w.tw = tw;
        return w;
    }

    static void check(String what, boolean ok, String detail) {
        System.out.println((ok ? "PASS " : "FAIL ") + what + "  [" + detail + "]");
        if (!ok) {
            failures++;
        }
    }
}
