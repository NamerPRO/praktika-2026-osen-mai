package lab.detector;

import java.util.ArrayList;
import java.util.Comparator;
import java.util.List;
import java.util.Map;

import lab.common.Json;
import lab.common.Stats;

/**
 * Каналы {@code H_meta} (Metaspace, §9) и {@code H_native} (рост вне heap, §10).
 */
public final class MetaNative {

    /** Результат H_meta. */
    public static final class MetaResult {
        public String status = "UNAVAILABLE";
        public int n;
        public double tObs = Double.NaN;
        public double bUsed = Double.NaN;
        public double scaleUsed = Double.NaN;
        public double deltaMetaMin = Double.NaN;
        public double Lm1 = Double.NaN;
        public double Um1 = Double.NaN;
        public double sMeta = Double.NaN;
        public boolean uncertain;
        public boolean metaUnbounded;
        public boolean committedLagging;
        public double bCom = Double.NaN;
        public double committedLast = Double.NaN;
        public boolean hasLimit;
        public double metaLimit = Double.NaN;
        public double xM2 = Double.NaN;
        public double rUnload = Double.NaN;
        public Risk.SeriesRisk risk;
        public final List<String> labels = new ArrayList<>();
        public final List<String> notes = new ArrayList<>();

        public Map<String, Object> toJson() {
            Map<String, Object> m = Json.obj();
            m.put("status", status);
            m.put("n", n);
            m.put("tObs", tObs);
            m.put("b_meta_used", bUsed);
            m.put("Meta_scale_used", scaleUsed);
            m.put("deltaMeta_min", deltaMetaMin);
            m.put("L_m1", Lm1);
            m.put("U_m1", Um1);
            m.put("S_meta", sMeta);
            m.put("uncertain", uncertain);
            m.put("META_UNBOUNDED", metaUnbounded);
            m.put("COMMITTED_LAGGING", committedLagging);
            m.put("b_meta_committed", bCom);
            m.put("Committed_last", committedLast);
            m.put("hasMetaLimit", hasLimit);
            m.put("metaLimit", metaLimit);
            m.put("x_m2", xM2);
            m.put("r_unload", rUnload);
            m.put("risk", risk == null ? null : risk.toJson());
            m.put("labels", new ArrayList<Object>(labels));
            m.put("notes", new ArrayList<Object>(notes));
            return m;
        }
    }

    /** Результат H_native. */
    public static final class NativeResult {
        public String status = "UNAVAILABLE";
        public double bCont = Double.NaN;
        public double bHeap = Double.NaN;
        public double bRes = Double.NaN;
        public double bAnon = Double.NaN;
        public double mScale = Double.NaN;
        public double lRes = Double.NaN;
        public boolean residualGrowth;
        public boolean uncertain;
        public boolean spansMismatch;
        public double truncationFrac = Double.NaN;
        public boolean hasLimit;
        public double mLimit = Double.NaN;
        public double memCurLast = Double.NaN;
        public int nCommon = 0;
        public Risk.SeriesRisk risk;
        public final List<String> labels = new ArrayList<>();
        public final List<String> notes = new ArrayList<>();

        public Map<String, Object> toJson() {
            Map<String, Object> m = Json.obj();
            m.put("status", status);
            m.put("b_cont", bCont);
            m.put("b_heap", bHeap);
            m.put("b_res", bRes);
            m.put("b_anon", bAnon);
            m.put("M_scale", mScale);
            m.put("L_res", lRes);
            m.put("RESIDUAL_GROWTH", residualGrowth);
            m.put("uncertain", uncertain);
            m.put("SERIES_SPANS_MISMATCH", spansMismatch);
            m.put("truncationFrac", truncationFrac);
            m.put("hasContainerLimit", hasLimit);
            m.put("M_limit", mLimit);
            m.put("MemCur_last", memCurLast);
            m.put("nCommon", nCommon);
            m.put("risk", risk == null ? null : risk.toJson());
            m.put("labels", new ArrayList<Object>(labels));
            m.put("notes", new ArrayList<Object>(notes));
            return m;
        }
    }

    public static MetaResult meta(Bundle b, Params p, Warmup.Result warm) {
        MetaResult r = new MetaResult();
        if (b.metaspace.isEmpty()) {
            r.status = "UNAVAILABLE";
            return r;
        }
        double tw = warm.tw;
        List<Bundle.MetaSample> ms = new ArrayList<>();
        for (Bundle.MetaSample m : b.metaspace) {
            if (m.t() >= tw) {
                ms.add(m);
            }
        }
        ms.sort(Comparator.comparingDouble(Bundle.MetaSample::t));
        r.n = ms.size();
        if (r.n == 0) {
            r.status = "UNAVAILABLE";
            r.notes.add("NO_METASPACE_AFTER_TW");
            return r;
        }
        r.status = r.n >= 5 ? "VALID" : r.n >= 3 ? "DEGRADED" : "INSUFFICIENT";

        double[] t = new double[r.n];
        double[] used = new double[r.n];
        double[] com = new double[r.n];
        for (int i = 0; i < r.n; i++) {
            t[i] = ms.get(i).t();
            used[i] = ms.get(i).usedMiB();
            com[i] = ms.get(i).committedMiB();
        }
        r.tObs = t[r.n - 1] - t[0];
        if (r.n >= 3) {
            r.bUsed = Stats.theilSen(t, used);
            r.bCom = Stats.theilSen(t, com);
        }
        int[] early = Stats.earlyThird(r.n);
        double[] usedE = Stats.pick(used, early);
        double[] comE = Stats.pick(com, early);
        r.scaleUsed = Stats.median(usedE);
        r.deltaMetaMin = p.nuM * r.scaleUsed;
        if (r.tObs > 0 && !Double.isNaN(r.bUsed)) {
            r.Lm1 = r.deltaMetaMin / r.tObs;
            r.Um1 = p.gammaM * r.scaleUsed / r.tObs;
            double denom = r.Um1 - r.Lm1;
            r.sMeta = denom > 0 ? Stats.clip01((r.bUsed - r.Lm1) / denom) : 0.0;
        }
        // Защита базиса для маскирующего якоря CommittedMetaspace (§18).
        if (early.length >= 3) {
            double bE = Stats.theilSen(Stats.pick(t, early), comE);
            double dtauE = t[early[early.length - 1]] - t[early[0]];
            double medC = Stats.median(comE);
            if (medC == 0) {
                r.labels.add("BASELINE_UNAVAILABLE");
                r.uncertain = true;
            } else if (bE * dtauE >= p.epsE * medC) {
                r.labels.add("EARLY_BASE_UNSTABLE_COMMITTED_METASPACE");
                r.uncertain = true;
                r.status = "UNCERTAIN";
            }
        }
        // MaxMetaspaceSize
        boolean anyMax = false;
        double max = Double.NaN;
        for (Bundle.MetaSample m : ms) {
            if (m.hasMax()) {
                anyMax = true;
                max = Double.isNaN(max) ? m.maxMiB() : Math.max(max, m.maxMiB());
            }
        }
        r.hasLimit = anyMax;
        r.metaLimit = max;
        if (!anyMax) {
            r.metaUnbounded = true;
            r.labels.add("META_UNBOUNDED");
        }
        r.committedLast = com[r.n - 1];
        if (!Double.isNaN(r.bUsed) && !Double.isNaN(r.bCom) && r.bUsed > 0 && r.bCom <= 0) {
            r.committedLagging = true;
            r.labels.add("COMMITTED_LAGGING");
        }
        // Флаги активности загрузки/выгрузки классов (§9).
        long cl = 0;
        long cu = 0;
        for (Bundle.ClassEvent e : b.classLoad) {
            cl += e.classes();
        }
        for (Bundle.ClassEvent e : b.classUnload) {
            cu += e.classes();
        }
        r.xM2 = cl - (double) cu;
        r.rUnload = cl > 0 ? cu / (double) cl : Double.NaN;

        // Риск исчерпания Metaspace — целиком на Committed (§9).
        r.risk = Risk.forSeries(t, com, r.hasLimit, r.metaLimit, r.committedLast, null,
                r.committedLagging, p);
        return r;
    }

    public static NativeResult nativeMem(Bundle b, Params p, Warmup.Result warm, G1.Result g1) {
        NativeResult r = new NativeResult();
        if (b.container.isEmpty()) {
            r.status = "UNAVAILABLE";
            r.labels.add("NO_CONTAINER_DATA");
            return r;
        }
        // Сэмплы контейнера могут существовать, но не содержать ни одной
        // числовой метрики: на хосте Collector кладёт строки с null-полями
        // (cgroup недоступен). Это НЕ валидный канал: без метрик нельзя
        // считать ни b_cont, ни риск. Иначе получался status=VALID с
        // NaN-наклоном и risk.state=LIMIT_UNKNOWN — ложное «канал работает».
        boolean anyMetric = false;
        for (Bundle.ContSample s : b.container) {
            if (Double.isFinite(s.memCurMiB()) || Double.isFinite(s.anonMiB())
                    || Double.isFinite(s.rssMiB()) || Double.isFinite(s.fileMiB())) {
                anyMetric = true;
                break;
            }
        }
        if (!anyMetric) {
            r.status = "UNAVAILABLE";
            r.labels.add("NO_CONTAINER_DATA");
            r.notes.add("CONTAINER_SAMPLES_WITHOUT_METRICS");
            return r;
        }
        List<Bundle.ContSample> cs = new ArrayList<>(b.container);
        cs.sort(Comparator.comparingDouble(Bundle.ContSample::t));
        Bundle.ContSample last = cs.get(cs.size() - 1);
        r.hasLimit = last.hasLimit();
        r.mLimit = last.memLimitMiB();
        r.memCurLast = last.memCurMiB();

        double[] ct = new double[cs.size()];
        double[] cm = new double[cs.size()];
        double[] ca = new double[cs.size()];
        for (int i = 0; i < cs.size(); i++) {
            ct[i] = cs.get(i).t();
            cm[i] = cs.get(i).memCurMiB();
            ca[i] = cs.get(i).anonMiB();
        }
        int[] earlyC = Stats.earlyThird(cm.length);
        r.mScale = Stats.median(Stats.pick(cm, earlyC));
        // Защита базиса маскирующего якоря MemCur (§18).
        if (earlyC.length >= 3 && !Double.isNaN(r.mScale)) {
            double bE = Stats.theilSen(Stats.pick(ct, earlyC), Stats.pick(cm, earlyC));
            double dtauE = ct[earlyC[earlyC.length - 1]] - ct[earlyC[0]];
            if (r.mScale == 0) {
                r.labels.add("BASELINE_UNAVAILABLE");
                r.uncertain = true;
            } else if (bE * dtauE >= p.epsE * r.mScale) {
                r.labels.add("EARLY_BASE_UNSTABLE_MEMCUR");
                r.uncertain = true;
            }
        }
        r.lRes = p.nuRes * r.mScale / (p.dtResHours * 3600.0);

        if (g1.selected == null || g1.selected.isEmpty()) {
            r.status = "INSUFFICIENT";
            r.notes.add("NO_HEAP_SERIES_FOR_COMMON_INTERVAL");
            // всё равно отдаём общий тренд контейнера как контекст риска
            r.risk = Risk.forSeries(ct, cm, r.hasLimit, r.mLimit, r.memCurLast, null, false, p);
            return r;
        }
        double ht1 = g1.selected.get(0).t();
        double htn = g1.selected.get(g1.selected.size() - 1).t();
        double t1 = Math.max(ht1, ct[0]);
        double tn = Math.min(htn, ct[ct.length - 1]);
        if (!(tn > t1)) {
            r.status = "INSUFFICIENT";
            r.notes.add("NO_COMMON_INTERVAL");
            return r;
        }
        double[] ht = new double[g1.selected.size()];
        double[] hy = new double[g1.selected.size()];
        for (int i = 0; i < ht.length; i++) {
            ht[i] = g1.selected.get(i).t();
            hy[i] = g1.selected.get(i).heapUsedMiB();
        }
        Series hCommon = new Series("heap", ht, hy).window(t1, tn + 1e-9);
        Series cCommon = new Series("container", ct, cm).window(t1, tn + 1e-9);
        Series aCommon = new Series("anon", ct, ca).window(t1, tn + 1e-9);
        r.nCommon = Math.min(hCommon.size(), cCommon.size());
        double full = Math.max(ht.length, ct.length);
        if (full > 0) {
            int inside = hCommon.size() + cCommon.size();
            r.truncationFrac = 1.0 - inside / (2.0 * full);
            if (r.truncationFrac > p.mismatchedTruncationFrac) {
                r.spansMismatch = true;
                r.labels.add("SERIES_SPANS_MISMATCH");
            }
        }
        if (hCommon.size() >= 3 && cCommon.size() >= 3) {
            r.bCont = cCommon.slope();
            r.bHeap = hCommon.slope();
            if (!Double.isNaN(r.bCont) && !Double.isNaN(r.bHeap)) {
                r.bRes = r.bCont - r.bHeap;
                r.residualGrowth = r.bRes > r.lRes;
                if (r.residualGrowth) {
                    r.labels.add("RESIDUAL_GROWTH");
                }
            }
            if (aCommon.size() >= 3) {
                r.bAnon = aCommon.slope();
            }
            r.status = r.uncertain ? "UNCERTAIN" : "VALID";
        } else {
            r.status = "INSUFFICIENT";
        }
        r.risk = Risk.forSeries(ct, cm, r.hasLimit, r.mLimit, r.memCurLast, null, false, p);
        return r;
    }
}
