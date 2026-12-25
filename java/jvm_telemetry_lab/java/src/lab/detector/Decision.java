package lab.detector;

import java.util.ArrayList;
import java.util.List;

/**
 * Вердикты по {@code H_heap}/{@code H_meta} и уровень решения о запуске этапа 2
 * (Final2.md §14). Вердикт и решение разделены; капы §14.3 комбинируются,
 * применяется сильнейший.
 */
public final class Decision {

    public static final String NO_INDICATION = "NO_INDICATION";
    public static final String POTENTIAL_LEAK = "POTENTIAL_LEAK";
    public static final String HIGH_SUSPICION = "HIGH_SUSPICION";
    public static final String INSUFFICIENT_DATA = "INSUFFICIENT_DATA";

    private static int rank(String v) {
        switch (v) {
            case NO_INDICATION: return 0;
            case POTENTIAL_LEAK: return 1;
            case HIGH_SUSPICION: return 2;
            default: return -1;
        }
    }

    public static final class Caps {
        public boolean warmCapped;
        public String warmReason;
        public boolean shortObs;
        public boolean g2Only;
        public boolean youngSeries;
        public int seriesPriority = 0;
        public String seriesType;
        public boolean degraded;
        public boolean v10a;
        public String exposureStatus;
        public boolean verdictEligible = true;
        public final List<String> applied = new ArrayList<>();
    }

    public static final class HeapVerdict {
        public String verdict = INSUFFICIENT_DATA;
        public String path;
        public int k;
        public double score = Double.NaN;
        public final List<String> labels = new ArrayList<>();

        public java.util.Map<String, Object> toJson() {
            java.util.Map<String, Object> m = lab.common.Json.obj();
            m.put("verdict", verdict);
            m.put("path", path);
            m.put("k", k);
            m.put("score", score);
            m.put("labels", new ArrayList<Object>(labels));
            return m;
        }
    }

    /** Вердикт для конкретного значения индекса и порога (для журнала §20.3). */
    public static String verdictFromScore(double s, int k, double tTrigger, Caps caps) {
        if (Double.isNaN(s)) {
            return INSUFFICIENT_DATA;
        }
        String v;
        if (s < tTrigger) {
            v = NO_INDICATION;
        } else if (k == 2) {
            v = HIGH_SUSPICION;
        } else {
            v = POTENTIAL_LEAK;
        }
        return applyCaps(v, k, caps);
    }

    public static String applyCaps(String v, int k, Caps caps) {
        if (rank(v) < 0) {
            return v;
        }
        if (caps.warmCapped && rank(v) > rank(POTENTIAL_LEAK)) {
            v = POTENTIAL_LEAK;
            caps.applied.add("CAP_WARMUP_" + caps.warmReason);
        }
        if (caps.shortObs && rank(v) > rank(POTENTIAL_LEAK)) {
            v = POTENTIAL_LEAK;
            caps.applied.add("CAP_SHORT_OBS");
        }
        if (caps.g2Only && rank(v) > rank(POTENTIAL_LEAK)) {
            v = POTENTIAL_LEAK;
            caps.applied.add("CAP_G2_ONLY");
        }
        if (caps.youngSeries && caps.seriesPriority == 3 && HIGH_SUSPICION.equals(v) && k < 2) {
            v = POTENTIAL_LEAK;
            caps.applied.add("CAP_YOUNG_SERIES_K_LT_2");
        }
        if (caps.v10a && !caps.verdictEligible) {
            if ("INVALID".equals(caps.exposureStatus)) {
                caps.applied.add("CAP_EXPOSURE_INVALID");
                return INSUFFICIENT_DATA;
            }
            if (rank(v) >= rank(POTENTIAL_LEAK)) {
                caps.applied.add("CAP_EXPOSURE_MARGINAL");
                caps.applied.add("WOULD_BE_" + v);
                return INSUFFICIENT_DATA;
            }
            caps.applied.add("EXPOSURE_MARGINAL");
        }
        return v;
    }

    /** Полный вердикт H_heap по §14.2 с капами §14.3. */
    public static HeapVerdict heap(Params p, Calibration.Result cal, G1.Result g1, G2.Result g2,
                                   Aggregate.Result agg, Warmup.Result warm, double tTrigger) {
        HeapVerdict hv = new HeapVerdict();
        boolean g1InA = (g1 != null && "VALID".equals(g1.status) || g1 != null && "DEGRADED".equals(g1.status))
                && !cal.g1Excluded;
        boolean g2InA = g2 != null && ("VALID".equals(g2.status) || "DEGRADED".equals(g2.status));

        Caps caps = new Caps();
        caps.warmCapped = warm.capped;
        caps.warmReason = warm.capReason;
        caps.shortObs = g1 != null && g1.shortObs;
        caps.seriesPriority = g1 == null ? 0 : g1.seriesPriority;
        caps.seriesType = g1 == null ? null : g1.seriesType;
        caps.youngSeries = caps.seriesPriority == 3;
        caps.v10a = g1 != null && "V10A".equals(g1.g1Mode);
        caps.exposureStatus = g1 == null ? null : g1.exposureStatus;
        caps.verdictEligible = g1 == null || g1.verdictEligible;
        caps.degraded = (g1 != null && "DEGRADED".equals(g1.status))
                || (g2 != null && "DEGRADED".equals(g2.status));

        String base;
        if (g1InA) {
            hv.k = agg.k;
            hv.score = agg.sHeap;
            base = verdictFromScore(agg.sHeap, agg.k, tTrigger, caps);
            hv.path = "G1_PRIMARY";
            if ("II".equals(cal.zone)) {
                hv.labels.add("G1_WEAK_SEPARATION");
            }
            if ("SKIPPED".equals(cal.zone)) {
                hv.labels.add("G1_UNCALIBRATED");
            }
        } else if (g2InA && g2.sG2 >= tTrigger) {
            base = POTENTIAL_LEAK;
            hv.path = "G2_ONLY_NO_GC_DATA";
            hv.score = g2.sG2;
            hv.k = agg.k;
            caps.g2Only = true;
            hv.labels.add("G2_ONLY");
            base = applyCaps(base, hv.k, caps);
        } else {
            base = INSUFFICIENT_DATA;
            hv.path = g1 == null ? "NO_CHANNELS" : "G1_NOT_IN_A";
            hv.k = agg.k;
            hv.score = agg.sHeap;
        }
        hv.verdict = base;
        if (caps.v10a && !caps.verdictEligible
                && INSUFFICIENT_DATA.equals(hv.verdict)
                && "G1_PRIMARY".equals(hv.path)) {
            hv.path = "G1_PRIMARY_EXPOSURE_CAPPED";
        }
        hv.labels.addAll(caps.applied);
        if (caps.seriesPriority == 2) {
            hv.labels.add("OLD_GEN_SERIES");
        } else if (caps.seriesPriority == 3) {
            hv.labels.add("YOUNG_SERIES");
        }
        if (caps.degraded) {
            hv.labels.add("DEGRADED_STATUS");
        }
        if (g1 != null) {
            hv.labels.addAll(g1.labels);
        }
        if (g2 != null) {
            hv.labels.addAll(g2.labels);
        }
        return hv;
    }

    public static final class MetaVerdict {
        public String verdict;
        public boolean classloaderAnalysis;

        public java.util.Map<String, Object> toJson() {
            java.util.Map<String, Object> m = lab.common.Json.obj();
            m.put("verdict", verdict);
            m.put("classloaderAnalysisRequested", classloaderAnalysis);
            return m;
        }
    }

    public static MetaVerdict metaVerdict(Params p, MetaNative.MetaResult meta) {
        MetaVerdict mv = new MetaVerdict();
        if (meta == null || Double.isNaN(meta.sMeta)) {
            mv.verdict = "INSUFFICIENT_DATA";
            return mv;
        }
        if (meta.sMeta >= p.tMeta) {
            mv.verdict = "META_SUSPICION";
            mv.classloaderAnalysis = true;
        } else {
            mv.verdict = "NO_INDICATION";
        }
        return mv;
    }

    public static final class Stage2Decision {
        public boolean runStage2;
        public String reason;
        public boolean nmtDiagnostics;
        public final List<String> actions = new ArrayList<>();

        public java.util.Map<String, Object> toJson() {
            java.util.Map<String, Object> m = lab.common.Json.obj();
            m.put("runStage2", runStage2);
            m.put("reason", reason);
            m.put("nmtDiagnostics", nmtDiagnostics);
            m.put("actions", new ArrayList<Object>(actions));
            return m;
        }
    }

    public static Stage2Decision stage2(Params p, HeapVerdict hv, G1.Result g1, Risk.SeriesRisk heapRisk,
                                        Risk.SeriesRisk contRisk, Risk.SeriesRisk metaRisk,
                                        MetaNative.MetaResult meta, MetaNative.NativeResult nat) {
        Stage2Decision d = new Stage2Decision();
        boolean leak = rank(hv.verdict) >= rank(POTENTIAL_LEAK);
        boolean pressure = g1 != null && g1.capacityPressure;
        boolean urgent = (heapRisk != null && "FINITE_ESTIMATE".equals(heapRisk.state) && heapRisk.urgent)
                || (contRisk != null && "FINITE_ESTIMATE".equals(contRisk.state) && contRisk.urgent)
                || (metaRisk != null && "FINITE_ESTIMATE".equals(metaRisk.state) && metaRisk.urgent);
        boolean limitReached = (heapRisk != null && "LIMIT_REACHED".equals(heapRisk.state))
                || (contRisk != null && "LIMIT_REACHED".equals(contRisk.state));

        d.runStage2 = leak || pressure || urgent || limitReached;
        if (leak) {
            d.reason = "LEAK_SUSPICION" + (HIGH_SUSPICION.equals(hv.verdict) ? "" : "_PRELIMINARY");
        } else if (pressure) {
            d.reason = "CAPACITY_PRESSURE";
        } else if (limitReached) {
            d.reason = "OOM_URGENCY";
        } else if (urgent) {
            d.reason = "OOM_URGENCY";
        } else {
            d.reason = "NONE";
        }
        if (meta != null && !Double.isNaN(meta.sMeta) && meta.sMeta >= p.tMeta) {
            d.actions.add("CLASSLOADER_ANALYSIS");
        }
        if (nat != null && nat.residualGrowth) {
            d.nmtDiagnostics = true;
            d.actions.add("NMT_DIAGNOSTICS");
        }
        return d;
    }
}
