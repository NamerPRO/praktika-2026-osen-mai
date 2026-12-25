package lab.detector;

import java.util.ArrayList;
import java.util.List;

import lab.common.Stats;

/**
 * v10-A reference implementation: strict Full-only G1 with duration-normalized
 * score.
 *
 * <p>Two deliberate differences from v9 {@link G1}:</p>
 * <ol>
 *   <li><b>No fallback.</b> Only Full/major GC after-GC points are used. Mixed
 *       and Young are excluded. If fewer than 3 Full points exist, the result is
 *       {@code INSUFFICIENT} — it never silently switches to Old/Young/Mixed.</li>
 *   <li><b>Duration normalization.</b> The score uses
 *       {@code dH_ref = bH * tDurFix} instead of {@code dH = bH * tObs}, so the
 *       same constant-rate leak yields the same S on different observation
 *       lengths.</li>
 * </ol>
 *
 * <p>Everything else (Theil–Sen, deltaH_min, e, S_v2) is identical to v9.
 * This class is the reference used by {@link G1V10A}; it is not wired into
 * the frozen v9 path.</p>
 */
public final class G1FullOnly {

    private static final double DEDUP_DT = 1.0;
    private static final double DISCORDANT_MIB = 0.5;

    public static final class Result {
        public String status = "INSUFFICIENT";
        public int n;
        public double tObs = Double.NaN;
        public double bH = Double.NaN;
        public double deltaHatObs = Double.NaN;  // v9 quantity: bH * tObs
        public double deltaHatRef = Double.NaN;  // v10: bH * tDurFix
        public double deltaHMin = Double.NaN;
        public double hMaxR = Double.NaN;
        public double eRef = Double.NaN;
        public double sRef = Double.NaN;
        public int collapsed;
        public int discordant;
        public final List<String> labels = new ArrayList<>();
        public List<Bundle.GcEvent> selected = new ArrayList<>();
    }

    private G1FullOnly() {
    }

    public static Result compute(Bundle b, Params p, Warmup.Result warm) {
        List<Bundle.GcEvent> pts = new ArrayList<>();
        if (b != null && b.gc != null && warm != null) {
            for (Bundle.GcEvent e : b.gc) {
                if (!"After GC".equals(e.when())) {
                    continue;
                }
                if (!G1.isMajor(e.name())) {
                    continue;
                }
                if (e.t() < warm.tw) {
                    continue;
                }
                if (Double.isNaN(e.heapUsedMiB())) {
                    continue;
                }
                pts.add(e);
            }
        }
        // Preserve bundle order: v9 dedup is order-dependent (LEAK_081 has
        // 509 out-of-order Full events). Sorting here would silently become
        // a third v10-A change and alter the 081 series (443 -> 160 points).
        Result r = new Result();
        List<Bundle.GcEvent> out = new ArrayList<>();
        for (Bundle.GcEvent e : pts) {
            if (!out.isEmpty() && e.t() - out.get(out.size() - 1).t() <= DEDUP_DT) {
                Bundle.GcEvent prev = out.get(out.size() - 1);
                if (Math.abs(e.heapUsedMiB() - prev.heapUsedMiB()) > DISCORDANT_MIB) {
                    r.discordant++;
                    if (!r.labels.contains("COLLAPSE_DISCORDANT")) {
                        r.labels.add("COLLAPSE_DISCORDANT");
                    }
                }
                r.collapsed++;
                out.set(out.size() - 1, e);
            } else {
                out.add(e);
            }
        }
        r.n = out.size();
        r.selected = out;
        if (r.n < 3) {
            r.labels.add("NO_SERIES_WITH_3_FULL_POINTS");
            return r; // INSUFFICIENT, no fallback
        }

        double[] t = new double[r.n];
        double[] y = new double[r.n];
        for (int i = 0; i < r.n; i++) {
            t[i] = out.get(i).t();
            y[i] = out.get(i).heapUsedMiB();
        }
        double hMax = Double.NaN;
        for (Bundle.GcEvent e : out) {
            if (!Double.isNaN(e.heapMaxMiB()) && e.heapMaxMiB() > 0) {
                hMax = Double.isNaN(hMax) ? e.heapMaxMiB() : Math.max(hMax, e.heapMaxMiB());
            }
        }
        if (Double.isNaN(hMax) && b.heap != null) {
            for (Bundle.HeapSample hs : b.heap) {
                if (hs.hasMax()) {
                    hMax = Double.isNaN(hMax) ? hs.maxMiB() : Math.max(hMax, hs.maxMiB());
                }
            }
        }
        if (Double.isNaN(hMax)) {
            hMax = 512.0; // same capacity default as the stand
            r.labels.add("HMAX_DEFAULT_512");
        }
        r.hMaxR = hMax;

        return computeSeries(t, y, hMax, p, r);
    }

    /** Public for self-tests: pure computation on a Full-only series. */
    public static Result computeSeries(double[] t, double[] y, double hMax, Params p, Result r) {
        Series s = new Series("G1_FULL_ONLY", t, y);
        r.n = t.length;
        r.tObs = s.span();
        r.bH = s.slope();
        r.deltaHatObs = r.bH * r.tObs;
        r.deltaHatRef = r.bH * p.tDurFix;

        r.deltaHMin = deltaHMin(t, y, hMax, p);
        double denom = p.gamma * hMax - r.deltaHMin;
        if (Double.isNaN(r.bH) || !(denom > 0)) {
            r.eRef = Double.NaN;
            r.sRef = 0.0;
            r.labels.add("DEGENERATE_DENOMINATOR_F1");
            r.status = "DEGRADED";
            return r;
        }
        r.eRef = r.deltaHatRef / denom;
        double a = p.sNormA;
        r.sRef = r.eRef / Math.sqrt(a * a + r.eRef * r.eRef);

        if (r.n >= p.nMinValid && r.tObs >= p.tObsMin) {
            r.status = "VALID";
        } else {
            r.status = "DEGRADED";
            if (r.n >= 3 && r.n <= 4) {
                r.labels.add("DEGRADED_FEW_POINTS");
            }
            if (r.tObs < p.tObsMin) {
                r.labels.add("SHORT_OBS");
            }
        }
        return r;
    }

    /** Same deltaH_min anchor as v9 G1 (early third, capacity floor). */
    static double deltaHMin(double[] t, double[] y, double hMax, Params p) {
        int[] earlyIdx = Stats.earlyThird(y.length);
        if (earlyIdx.length >= 3) {
            double[] earlyY = Stats.pick(y, earlyIdx);
            double medE = Stats.median(earlyY);
            if (medE == 0) {
                return p.nu * hMax;
            }
            double hFreeE = hMax - medE;
            return p.nu * Math.max(hFreeE, p.epsH * hMax);
        }
        return p.nu * hMax;
    }
}
