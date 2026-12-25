package lab.detector;

import java.util.ArrayList;
import java.util.List;
import java.util.Map;

import lab.common.Json;
import lab.common.Stats;

/**
 * Сопоставление окон по нагрузке D_L (Final2.md §11).
 *
 * <p>Пул: окна длины Δ_w, содержащие ≥ 1 сборку выбранного типа серии G1 и
 * полные данные нагрузки (RPS/Conc/Queue); отклик окна — последняя такая сборка.
 * Исключение аномалий по A_m, расстояние d_m (режимы ABS_REL и MAD), жадное
 * парование один-к-одному, d_i по парам и d_matched.</p>
 */
public final class LoadMatcher {

    public static final class Window {
        public double t;          // время отклика (последняя сборка окна)
        public double H;          // heapUsed [MiB]
        public double rps;
        public double conc;
        public double queue;
        public boolean fullLoad;
        public double rFreed = Double.NaN;   // для §6.5, если доступно
        public double alloc = Double.NaN;    // прокси A_w [MiB/s]
        public int idx;
    }

    public static final class Result {
        public String outcome = "INSUFFICIENT_LOAD_DATA";
        public double dMatched = Double.NaN;
        public int nPairs;
        public int nPool;
        public int nExcluded;
        public final List<int[]> pairs = new ArrayList<>();
        public final List<String> labels = new ArrayList<>();
        public final List<Object> detail = Json.arr();

        public Map<String, Object> toJson() {
            Map<String, Object> m = Json.obj();
            m.put("outcome", outcome);
            m.put("dMatched", dMatched);
            m.put("nPairs", nPairs);
            m.put("nPool", nPool);
            m.put("nExcluded", nExcluded);
            m.put("labels", new ArrayList<Object>(labels));
            m.put("pairs", detail);
            return m;
        }
    }

    public static Result compute(List<Window> pool, Params p, double hMaxR,
                                 double bH, double tObs) {
        Result r = new Result();
        r.nPool = pool.size();

        List<Window> full = new ArrayList<>();
        for (Window w : pool) {
            if (w.fullLoad && !Double.isNaN(w.H)) {
                full.add(w);
            }
        }
        if (full.size() < p.minPairs) {
            // Не хватает окон с полной нагрузкой — либо данных нагрузки нет вовсе.
            r.outcome = "INSUFFICIENT_LOAD_DATA";
            r.labels.add("INSUFFICIENT_LOAD_DATA");
            return r;
        }

        // --- исключение аномалий по нагрузке -----------------------------------
        double[][] feats = new double[3][full.size()];
        for (int i = 0; i < full.size(); i++) {
            feats[0][i] = full.get(i).rps;
            feats[1][i] = full.get(i).conc;
            feats[2][i] = full.get(i).queue;
        }
        double[] absDelta = {p.dAbsRps, p.dAbsConc, p.dAbsQueue};
        boolean[] anomalous = new boolean[full.size()];
        List<Object> anomalyReport = Json.arr();
        for (int f = 0; f < 3; f++) {
            double med = Stats.median(feats[f]);
            double mad = Stats.mad(feats[f]);
            for (int i = 0; i < full.size(); i++) {
                double a;
                if (mad > 0) {
                    a = Math.abs(feats[f][i] - med) / mad;
                } else {
                    a = Math.abs(feats[f][i] - med) / absDelta[f];
                }
                if (a > p.thetaR) {
                    anomalous[i] = true;
                    Map<String, Object> d = Json.obj();
                    d.put("feature", f);
                    d.put("windowIdx", full.get(i).idx);
                    d.put("A", a);
                    anomalyReport.add(d);
                }
            }
        }
        List<Window> kept = new ArrayList<>();
        for (int i = 0; i < full.size(); i++) {
            if (anomalous[i]) {
                r.nExcluded++;
                r.labels.add("ANOMALOUS_LOAD");
            } else {
                kept.add(full.get(i));
            }
        }
        r.detail.addAll(anomalyReport);
        if (kept.size() < p.minPairs) {
            r.outcome = "UNMATCHED_LOAD";
            return r;
        }

        // --- трети и расстояние -------------------------------------------------
        int n = kept.size();
        List<Window> early = new ArrayList<>();
        List<Window> late = new ArrayList<>();
        for (int i = 0; i < n; i++) {
            if (i < (int) Math.ceil(n / 3.0)) {
                early.add(kept.get(i));
            }
        }
        for (int i = (int) Math.floor(2.0 * n / 3.0); i < n; i++) {
            late.add(kept.get(i));
        }

        double[] madFeat = new double[3];
        boolean[] featUsable = new boolean[3];
        for (int f = 0; f < 3; f++) {
            double[] vals = new double[kept.size()];
            for (int i = 0; i < vals.length; i++) {
                vals[i] = feat(kept.get(i), f);
            }
            madFeat[f] = Stats.mad(vals);
            featUsable[f] = true;
        }

        boolean madMode = "MAD".equals(p.loadMode);
        boolean[] used = new boolean[3];
        for (int f = 0; f < 3; f++) {
            used[f] = true;
            if (madMode && madFeat[f] <= 0) {
                used[f] = false;
            }
        }

        // Жадное парование: поздние в хронологическом порядке, каждому — свободное
        // раннее с минимальным D_L <= 1 (при равенстве — более раннее).
        boolean[] takenEarly = new boolean[early.size()];
        for (Window lw : late) {
            double best = Double.POSITIVE_INFINITY;
            int bestIdx = -1;
            for (int i = 0; i < early.size(); i++) {
                if (takenEarly[i]) {
                    continue;
                }
                double d = distance(early.get(i), lw, used, madFeat, p);
                if (d < best) {
                    best = d;
                    bestIdx = i;
                }
            }
            if (bestIdx >= 0 && best <= 1.0) {
                takenEarly[bestIdx] = true;
                r.pairs.add(new int[]{early.get(bestIdx).idx, lw.idx});
                Map<String, Object> d = Json.obj();
                d.put("earlyIdx", early.get(bestIdx).idx);
                d.put("lateIdx", lw.idx);
                d.put("DL", best);
                d.put("Hearly", early.get(bestIdx).H);
                d.put("Hlate", lw.H);
                r.detail.add(d);
            }
        }
        r.nPairs = r.pairs.size();
        if (r.nPairs < p.minPairs) {
            r.outcome = "UNMATCHED_LOAD";
            return r;
        }

        double hMin = p.thetaH * hMaxR;
        double[] di = new double[r.nPairs];
        Map<Integer, Window> byIdx = new java.util.HashMap<>();
        for (Window w : kept) {
            byIdx.put(w.idx, w);
        }
        for (int i = 0; i < r.nPairs; i++) {
            int[] pr = r.pairs.get(i);
            Window e = byIdx.get(pr[0]);
            Window l = byIdx.get(pr[1]);
            di[i] = (l.H - e.H) / Math.max(e.H, hMin);
        }
        r.dMatched = Stats.median(di);
        if (r.dMatched >= p.thetaMatched) {
            r.outcome = "MATCHED_LOAD_GROWTH";
        } else {
            r.outcome = "LOAD_EXPLAINS_PART_OF_GROWTH";
        }
        return r;
    }

    private static double feat(Window w, int f) {
        return f == 0 ? w.rps : f == 1 ? w.conc : w.queue;
    }

    private static double distance(Window a, Window b, boolean[] used, double[] madFeat, Params p) {
        double sum = 0;
        double[] dAbs = {p.dAbsRps, p.dAbsConc, p.dAbsQueue};
        double[] dRel = {p.dRelRps, p.dRelConc, p.dRelQueue};
        boolean madMode = "MAD".equals(p.loadMode);
        for (int f = 0; f < 3; f++) {
            if (!used[f]) {
                continue;
            }
            double x = feat(a, f);
            double y = feat(b, f);
            double d;
            if (madMode) {
                d = Math.abs(x - y) / (p.kD * madFeat[f]);
            } else {
                d = Math.abs(x - y) / (dAbs[f] + dRel[f] * Math.max(x, y));
            }
            sum += d * d;
        }
        return Math.sqrt(sum);
    }
}
