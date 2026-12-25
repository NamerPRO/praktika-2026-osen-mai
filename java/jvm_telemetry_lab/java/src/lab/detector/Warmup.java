package lab.detector;

import java.util.ArrayList;
import java.util.List;
import java.util.Map;

import lab.common.Json;
import lab.common.Stats;

/**
 * Процедура прогрева T_w из Final2.md §4 (финальная процедура).
 *
 * <p>Исходные данные — события {@code ClassLoad} (кумулятивное число загруженных
 * классов). Скорость загрузки ℓ_j считается по окнам длины Δ_w^cl; окна —
 * контурные (по длительности). Все исходы дают явные метки; при
 * {@code WARMUP_UNCERTAIN}/{@code REPEATED_LOADING_BURSTS} вердикт капится
 * ≤ {@code POTENTIAL_LEAK} (§4, §14.3).</p>
 */
public final class Warmup {

    public static final class Result {
        public String status = "NO_WARMUP_BURST";
        public double tw;
        public int j;                 // число окон
        public int jInit;
        public int jStar = -1;
        public double lRef = Double.NaN;
        public double[] lj = new double[0];
        public boolean[] hot = new boolean[0];
        public int hR = -1;
        public double u = Double.NaN;
        public double p010 = Double.NaN;
        public int kStable;
        public boolean capped;
        public String capReason;
        public boolean insufficient;   // T_end - T_w < T_post_min
        public final List<String> notes = new ArrayList<>();

        public Map<String, Object> toJson() {
            Map<String, Object> m = Json.obj();
            m.put("status", status);
            m.put("Tw", tw);
            m.put("J", j);
            m.put("Jinit", jInit);
            m.put("jStar", jStar);
            m.put("lRef", lRef);
            m.put("Kstable", kStable);
            m.put("hR", hR);
            m.put("U", u);
            m.put("P010", p010);
            m.put("capped", capped);
            m.put("capReason", capReason);
            m.put("insufficient", insufficient);
            List<Object> l = Json.arr();
            for (double v : lj) {
                l.add(v);
            }
            m.put("lj", l);
            List<Object> h = Json.arr();
            for (boolean v : hot) {
                h.add(v);
            }
            m.put("hot", h);
            List<Object> n = Json.arr();
            n.addAll(notes);
            m.put("notes", n);
            return m;
        }
    }

    public static Result compute(Bundle b, Params p) {
        Result r = new Result();
        double tStart = b.tStart;
        double tEnd = b.tEnd;

        // Дополнительный источник WARMUP_UNCERTAIN: запись начата вскоре после старта JVM.
        boolean jvmClose = false;
        if (b.hasJvmStart && !Double.isNaN(tStart)) {
            jvmClose = (tStart - b.jvmStart) < p.tJvmMin;
        }

        if (b.classLoad.size() < 2) {
            // Fallback без ClassLoad-событий (§4).
            double tw = Math.min(tEnd, tStart + Math.max(p.tWFrac * b.tDur, p.tWMin));
            r.tw = tw;
            r.status = "NO_WARMUP_BURST";
            r.capped = jvmClose;
            r.capReason = jvmClose ? "WARMUP_UNCERTAIN" : null;
            if (jvmClose) {
                r.status = "WARMUP_UNCERTAIN";
            }
            r.notes.add("WARMUP_FALLBACK_NO_CLASSLOAD");
            checkPost(r, b, p);
            return r;
        }

        // Оконная скорость загрузки классов.
        int j = (int) Math.floor(Math.max(0, b.tDur) / p.deltaWCl);
        r.j = j;
        r.kStable = Math.max(2, (int) Math.ceil(p.tStable / p.deltaWCl));
        if (j < 1) {
            r.notes.add("NO_CLASSLOAD_WINDOWS");
            double tw = Math.min(tEnd, tStart + Math.max(p.tWFrac * b.tDur, p.tWMin));
            r.tw = tw;
            r.status = jvmClose ? "WARMUP_UNCERTAIN" : "NO_WARMUP_BURST";
            r.capped = jvmClose;
            r.capReason = jvmClose ? "WARMUP_UNCERTAIN" : null;
            checkPost(r, b, p);
            return r;
        }

        double[] lj = new double[j];
        for (Bundle.ClassEvent e : b.classLoad) {
            int wi = (int) Math.floor((e.t() - tStart) / p.deltaWCl);
            if (wi >= 0 && wi < j) {
                lj[wi] += e.classes();
            }
        }
        for (int i = 0; i < j; i++) {
            lj[i] /= p.deltaWCl;
        }
        r.lj = lj;
        r.jInit = Math.max(3, (int) Math.ceil(j / 4.0));
        double lref = Double.NEGATIVE_INFINITY;
        for (int i = 0; i < Math.min(r.jInit, j); i++) {
            lref = Math.max(lref, lj[i]);
        }
        r.lRef = lref;
        boolean[] hot = new boolean[j];
        for (int i = 0; i < j; i++) {
            hot[i] = lj[i] > p.thetaL * lref;
        }
        r.hot = hot;

        // j* — первый индекс (1-based), с которого начинается тихий пробег K_stable окон.
        int kStable = r.kStable;
        int jStar = -1;
        for (int s = 1; s + kStable - 1 <= j; s++) {
            boolean quiet = true;
            for (int i = s; i <= s + kStable - 1; i++) {
                if (hot[i - 1]) {
                    quiet = false;
                    break;
                }
            }
            if (quiet) {
                jStar = s;
                break;
            }
        }
        r.jStar = jStar;

        double[] sorted = lj.clone();
        double p010 = Stats.quantile7(sorted, 0.10);
        r.p010 = p010;
        double u = p010 > 0 ? maxOf(lj) / p010 : Double.POSITIVE_INFINITY;
        r.u = u;

        if (jStar > 0 && jStar <= r.jInit) {
            // Всплеск-структура есть (всплеск — раннее явление).
            int hR = 0;
            for (int i = jStar + kStable; i <= j; i++) {
                if (hot[i - 1]) {
                    hR++;
                }
            }
            r.hR = hR;
            r.tw = tStart + (jStar - 1) * p.deltaWCl;   // t_start(j*)
            r.status = "CLEAN_CASE";
            if (hR > p.sSpike) {
                r.status = "REPEATED_LOADING_BURSTS";
                r.capped = true;
                r.capReason = "REPEATED_LOADING_BURSTS";
            }
        } else {
            if (u <= p.kappaB) {
                r.status = "NO_WARMUP_BURST";
                r.tw = tStart;
            } else {
                r.status = "WARMUP_NOT_STABILIZED";
                r.tw = tStart;
                r.capped = true;
                r.capReason = "WARMUP_UNCERTAIN";
                r.status = "WARMUP_UNCERTAIN";
            }
        }
        if (jvmClose) {
            r.capped = true;
            r.capReason = "WARMUP_UNCERTAIN";
            if (!"WARMUP_UNCERTAIN".equals(r.status) && !"REPEATED_LOADING_BURSTS".equals(r.status)) {
                r.notes.add("JVM_START_TOO_CLOSE");
                r.status = "WARMUP_UNCERTAIN";
            }
        }
        checkPost(r, b, p);
        return r;
    }

    private static void checkPost(Result r, Bundle b, Params p) {
        if (b.tEnd - r.tw < p.tPostMin) {
            r.insufficient = true;
            r.status = "INSUFFICIENT_WARMUP";
        }
    }

    private static double maxOf(double[] a) {
        double m = Double.NEGATIVE_INFINITY;
        for (double v : a) {
            m = Math.max(m, v);
        }
        return m;
    }
}
