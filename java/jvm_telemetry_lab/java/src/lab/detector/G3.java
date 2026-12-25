package lab.detector;

import java.util.ArrayList;
import java.util.Comparator;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;

import lab.common.Json;
import lab.common.Stats;

/**
 * Канал G3 — атрибуция изменения состава кучи (Final2.md §8). Не триггер:
 * вердикт не порождает и не повышает (§8.3). Кандидаты и атрибуция.
 */
public final class G3 {

    public static final class Cand {
        public String cls;
        public double b;
        public double dTotal;
        public long dN;
        public double persistence;

        Map<String, Object> toJson() {
            Map<String, Object> m = Json.obj();
            m.put("class", cls);
            m.put("b_c", b);
            m.put("deltaS_total", dTotal);
            m.put("deltaN_total", dN);
            m.put("persistence", persistence);
            return m;
        }
    }

    public static final class Result {
        public String status = "UNAVAILABLE";
        public int k;
        public double x31 = 0;
        public double deltaHlive = Double.NaN;
        public double sigmaAttr = Double.NaN;
        public double deltaSSfloor = Double.NaN;
        public double bMin = Double.NaN;
        public boolean attributed;
        public boolean compositionChange;
        public double L31 = Double.NaN;
        public double U31 = Double.NaN;
        public final List<Cand> candidates = new ArrayList<>();
        public final List<String> labels = new ArrayList<>();
        public final List<String> notes = new ArrayList<>();

        public Map<String, Object> toJson() {
            Map<String, Object> m = Json.obj();
            m.put("status", status);
            m.put("K", k);
            m.put("x31", x31);
            m.put("deltaH_live", deltaHlive);
            m.put("sigma_attr", sigmaAttr);
            m.put("deltaS_floor", deltaSSfloor);
            m.put("b_min", bMin);
            m.put("ATTRIBUTED", attributed);
            m.put("COMPOSITION_CHANGE", compositionChange);
            m.put("L31", L31);
            m.put("U31", U31);
            List<Object> c = Json.arr();
            for (Cand cc : candidates) {
                c.add(cc.toJson());
            }
            m.put("candidates", c);
            m.put("labels", new ArrayList<Object>(labels));
            m.put("notes", new ArrayList<Object>(notes));
            return m;
        }
    }

    public static Result compute(Bundle b, Params p, Warmup.Result warm, G1.Result g1) {
        Result r = new Result();
        double tw = warm.tw;
        List<Bundle.CountSlice> slices = new ArrayList<>();
        for (Bundle.CountSlice s : b.objectCount) {
            if (s.t() >= tw) {
                slices.add(s);
            }
        }
        slices.sort(Comparator.comparingDouble(Bundle.CountSlice::t));
        r.k = slices.size();
        if (slices.isEmpty()) {
            r.status = "UNAVAILABLE";
            r.labels.add("G3_SOURCE_DISABLED");
            return r;
        }
        if (r.k <= 2) {
            r.status = "INSUFFICIENT";
            return r;
        }
        r.status = r.k >= 4 ? "VALID" : "DEGRADED";

        double hMaxR = g1.hMaxR;
        if (Double.isNaN(hMaxR)) {
            r.notes.add("H_MAX_R_UNAVAILABLE");
        }
        double t1 = slices.get(0).t();
        double tK = slices.get(r.k - 1).t();
        double span = tK - t1;

        // Матрица S_c(t_k) и N_c(t_k).
        Map<String, double[]> sByCls = new LinkedHashMap<>();
        Map<String, long[]> nByCls = new LinkedHashMap<>();
        for (int wi = 0; wi < slices.size(); wi++) {
            Bundle.CountSlice sl = slices.get(wi);
            for (Bundle.CountEntry e : sl.entries()) {
                double[] sArr = sByCls.computeIfAbsent(e.cls(), k -> new double[r.k]);
                long[] nArr = nByCls.computeIfAbsent(e.cls(), k -> new long[r.k]);
                sArr[wi] += e.totalSizeMiB();
                nArr[wi] += e.count();
            }
        }

        r.deltaSSfloor = p.nu3 * hMaxR;
        r.bMin = r.deltaSSfloor / span;
        r.L31 = g1.deltaHMin;
        r.U31 = p.gamma * hMaxR;

        double[] tArr = new double[r.k];
        for (int i = 0; i < r.k; i++) {
            tArr[i] = slices.get(i).t();
        }

        List<Cand> cands = new ArrayList<>();
        for (Map.Entry<String, double[]> en : sByCls.entrySet()) {
            String cls = en.getKey();
            double[] s = en.getValue();
            long[] n = nByCls.get(cls);
            double dTot = s[r.k - 1] - s[0];
            double bc = Stats.theilSen(tArr, s);
            int posSteps = 0;
            for (int kk = 1; kk < r.k; kk++) {
                if (n[kk] - n[kk - 1] > 0) {
                    posSteps++;
                }
            }
            if (bc > r.bMin && dTot >= r.deltaSSfloor) {
                Cand c = new Cand();
                c.cls = cls;
                c.b = bc;
                c.dTotal = dTot;
                c.dN = n[r.k - 1] - n[0];
                c.persistence = (r.k - 1) > 0 ? posSteps / (double) (r.k - 1) : Double.NaN;
                cands.add(c);
            }
        }
        cands.sort(Comparator.comparingDouble((Cand c) -> c.dTotal).reversed());
        r.candidates.addAll(cands);
        double x31 = 0;
        for (Cand c : cands) {
            x31 += c.dTotal;
        }
        r.x31 = x31;

        // ΔH_live = H(t_K) - H(t_1) по ряду G1 (ближайшие точки).
        double hK = nearestY(g1, tK);
        double h1 = nearestY(g1, t1);
        if (!Double.isNaN(hK) && !Double.isNaN(h1)) {
            r.deltaHlive = hK - h1;
            double denom = Math.max(r.deltaHlive, g1.deltaHMin);
            r.sigmaAttr = denom != 0 ? r.x31 / denom : Double.NaN;
            r.attributed = !Double.isNaN(r.sigmaAttr) && r.sigmaAttr >= p.sigmaMin;
            r.compositionChange = r.x31 >= r.L31 && r.deltaHlive <= 0;
            if (r.attributed) {
                r.labels.add("ATTRIBUTED");
            }
            if (r.compositionChange) {
                r.labels.add("COMPOSITION_CHANGE");
            }
        } else {
            r.notes.add("G1_SERIES_UNAVAILABLE_FOR_DELTA_H_LIVE");
        }
        return r;
    }

    private static double nearestY(G1.Result g1, double t) {
        if (g1.selected == null || g1.selected.isEmpty()) {
            return Double.NaN;
        }
        double best = Double.NaN;
        double bestD = Double.POSITIVE_INFINITY;
        for (Bundle.GcEvent e : g1.selected) {
            double d = Math.abs(e.t() - t);
            if (d < bestD) {
                bestD = d;
                best = e.heapUsedMiB();
            }
        }
        return best;
    }
}
