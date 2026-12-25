package lab.detector;

import java.util.ArrayList;
import java.util.List;
import java.util.Map;

import lab.common.Json;

/**
 * Оркестратор этапа 1: последовательность A–H из Final2.md §14.1.
 * Возвращает полный структурированный результат со всеми промежуточными
 * значениями, метками и диагностической информацией.
 */
public final class Detector {

    /** Полный результат: удобно и как JSON, и как объект. */
    public Map<String, Object> result;

    public static Map<String, Object> detect(Bundle b, Params p,
                                             List<Calibration.Record> k1,
                                             List<Double> k2Ratios,
                                             Map<String, Object> thresholds) {
        Map<String, Object> out = Json.obj();
        boolean v10a = "V10A".equals(p.g1Mode);
        out.put("detectorVersion", v10a ? "stage1-1.1-v10a" : "stage1-1.0");
        out.put("g1Mode", p.g1Mode);
        out.put("scoreBasis", v10a ? "REF_1800" : "OBS");
        out.put("runId", b.runId);
        out.put("appId", b.appId);
        out.put("scenarioId", b.scenarioId);
        out.put("scenarioType", b.scenarioType);
        out.put("scenarioClass", b.scenarioClass);
        out.put("seed", b.seed);

        p.validate();
        Map<String, Object> cfg = p.toJson();
        cfg.put("configProblems", new ArrayList<Object>(p.configProblems));
        out.put("config", cfg);

        // A/B. Калибровка и прогрев.
        Calibration.Result cal = Calibration.compute(k1, k2Ratios, p);
        out.put("calibration", cal.toJson());
        Warmup.Result warm = Warmup.compute(b, p);
        out.put("warmup", warm.toJson());

        // C. Каналы.
        G1.Result g1 = v10a ? G1V10A.compute(b, p, warm) : G1.compute(b, p, warm);
        G2.Result g2 = G2.compute(b, p, warm);
        G3.Result g3 = G3.compute(b, p, warm, g1);
        MetaNative.MetaResult meta = MetaNative.meta(b, p, warm);
        MetaNative.NativeResult nat = MetaNative.nativeMem(b, p, warm, g1);

        Map<String, Object> channels = Json.obj();
        channels.put("G1", g1.toJson());
        channels.put("G2", g2.toJson());
        channels.put("G3", g3.toJson());
        channels.put("H_meta", meta.toJson());
        channels.put("H_native", nat.toJson());
        out.put("channels", channels);

        // D. Агрегация.
        boolean g1Available = ("VALID".equals(g1.status) || "DEGRADED".equals(g1.status))
                && !cal.g1Excluded;
        boolean g2Available = "VALID".equals(g2.status) || "DEGRADED".equals(g2.status);
        Aggregate.Result agg = Aggregate.compute(p, cal, g1, g2, g1Available, g2Available);
        out.put("aggregation", agg.toJson());

        // E. Вердикты H_heap / H_meta.
        double tTrigger = p.tTrigger;
        Decision.HeapVerdict hv = Decision.heap(p, cal, g1, g2, agg, warm, tTrigger);
        Decision.MetaVerdict mv = Decision.metaVerdict(p, meta);
        out.put("verdicts", verdicts(p, cal, g1, g2, agg, warm, hv, mv, thresholds));

        // F. Риск T_OOM.
        Map<String, Object> risk = Json.obj();
        Risk.SeriesRisk heapRisk = riskOfSeries(g1, p);
        risk.put("heap", heapRisk.toJson());
        risk.put("container", nat.risk == null ? null : nat.risk.toJson());
        risk.put("metaspace", meta.risk == null ? null : meta.risk.toJson());
        out.put("risk", risk);

        // G. Уровень решения.
        Decision.Stage2Decision s2 = Decision.stage2(p, hv, g1, heapRisk, nat.risk, meta.risk, meta, nat);
        out.put("stage2", s2.toJson());

        // H. Сводка, метки, кандидаты, журнал.
        List<String> labels = new ArrayList<>();
        labels.addAll(hv.labels);
        labels.addAll(g3.labels);
        labels.addAll(meta.labels);
        labels.addAll(nat.labels);
        labels.addAll(warm.notes);
        labels.addAll(cal.labels);
        Map<String, Object> labelsOut = Json.obj();
        labelsOut.put("all", new ArrayList<Object>(labels));
        labelsOut.put("channelStatus", channelStatus(g1, g2, g3, meta, nat));
        out.put("labels", labelsOut);

        Map<String, Object> quality = Json.obj();
        quality.put("W_valid_over_W", g2.wTotal > 0 ? g2.wValid / (double) g2.wTotal : null);
        quality.put("collectionErrors", new ArrayList<Object>(b.collectionErrors));
        quality.put("collectionWarnings", new ArrayList<Object>(b.collectionWarnings));
        quality.put("configProblems", new ArrayList<Object>(p.configProblems));
        quality.put("globalStatus", !p.configProblems.isEmpty() ? "THRESHOLD_RANGE_INVALID"
                : warm.insufficient ? "INSUFFICIENT_DATA" : "OK");
        out.put("dataQuality", quality);

        out.put("candidates", candidates(g2, g3));
        out.put("journal", journal(b, p, cal, g1, g2, agg, hv, warm, thresholds, tTrigger));
        return out;
    }

    private static Map<String, Object> channelStatus(G1.Result g1, G2.Result g2, G3.Result g3,
                                                     MetaNative.MetaResult meta,
                                                     MetaNative.NativeResult nat) {
        Map<String, Object> m = Json.obj();
        m.put("G1", g1.status);
        m.put("G2", g2.status);
        m.put("G3", g3.status);
        m.put("H_meta", meta.status);
        m.put("H_native", nat.status);
        return m;
    }

    private static Map<String, Object> candidates(G2.Result g2, G3.Result g3) {
        Map<String, Object> m = Json.obj();
        List<Object> g2c = Json.arr();
        for (G2.ClassStat c : g2.candidates) {
            g2c.add(c.toJson());
        }
        List<Object> g3c = Json.arr();
        for (G3.Cand c : g3.candidates) {
            g3c.add(c.toJson());
        }
        m.put("G2", g2c);
        m.put("G3", g3c);
        return m;
    }

    private static Map<String, Object> verdicts(Params p, Calibration.Result cal, G1.Result g1,
                                                G2.Result g2, Aggregate.Result agg,
                                                Warmup.Result warm, Decision.HeapVerdict hv,
                                                Decision.MetaVerdict mv,
                                                Map<String, Object> thresholds) {
        Map<String, Object> m = Json.obj();
        m.put("H_heap", hv.toJson());
        m.put("H_meta", mv.toJson());
        Map<String, Object> byOp = Json.obj();
        double[] ts = operatorThresholds(p, thresholds);
        Decision.Caps caps = capsOf(g1, g2, warm);
        byOp.put("F0", Decision.verdictFromScore(agg.f0, hv.k, ts[0], caps));
        byOp.put("F1", Decision.verdictFromScore(agg.f1, hv.k, ts[1], caps));
        byOp.put("F2", Decision.verdictFromScore(agg.f2, hv.k, ts[2], caps));
        byOp.put("F3", Decision.verdictFromScore(agg.f3, hv.k, ts[3], caps));
        m.put("H_heap_byOperator", byOp);
        m.put("thresholdsUsed", thresholdMap(ts));
        return m;
    }

    private static Decision.Caps capsOf(G1.Result g1, G2.Result g2, Warmup.Result warm) {
        Decision.Caps c = new Decision.Caps();
        c.warmCapped = warm.capped;
        c.warmReason = warm.capReason;
        c.shortObs = g1 != null && g1.shortObs;
        c.seriesPriority = g1 == null ? 0 : g1.seriesPriority;
        c.seriesType = g1 == null ? null : g1.seriesType;
        c.youngSeries = c.seriesPriority == 3;
        c.v10a = g1 != null && "V10A".equals(g1.g1Mode);
        c.exposureStatus = g1 == null ? null : g1.exposureStatus;
        c.verdictEligible = g1 == null || g1.verdictEligible;
        return c;
    }

    private static double[] operatorThresholds(Params p, Map<String, Object> thresholds) {
        double t0 = p.tTrigger;
        double t1 = p.tTrigger;
        double t2 = p.tTrigger;
        double t3 = p.tTrigger;
        if (thresholds != null) {
            Double a = Json.dbl(thresholds, "T0", null);
            Double b = Json.dbl(thresholds, "T1", null);
            Double c = Json.dbl(thresholds, "T2", null);
            Double d = Json.dbl(thresholds, "T3", null);
            if (a != null) {
                t0 = a;
            }
            if (b != null) {
                t1 = b;
            }
            if (c != null) {
                t2 = c;
            }
            if (d != null) {
                t3 = d;
            }
        }
        return new double[]{t0, t1, t2, t3};
    }

    private static Map<String, Object> thresholdMap(double[] ts) {
        Map<String, Object> m = Json.obj();
        m.put("T0", ts[0]);
        m.put("T1", ts[1]);
        m.put("T2", ts[2]);
        m.put("T3", ts[3]);
        return m;
    }

    private static Risk.SeriesRisk riskOfSeries(G1.Result g1, Params p) {
        if (g1.selected == null || g1.selected.isEmpty()) {
            Risk.SeriesRisk r = new Risk.SeriesRisk();
            r.state = "INSUFFICIENT_DATA";
            return r;
        }
        double[] t = new double[g1.selected.size()];
        double[] y = new double[g1.selected.size()];
        for (int i = 0; i < t.length; i++) {
            t[i] = g1.selected.get(i).t();
            y[i] = g1.selected.get(i).heapUsedMiB();
        }
        return Risk.forSeries(t, y, !Double.isNaN(g1.hMaxR), g1.hMaxR, y[y.length - 1], null, false, p);
    }

    private static Map<String, Object> journal(Bundle b, Params p, Calibration.Result cal,
                                               G1.Result g1, G2.Result g2, Aggregate.Result agg,
                                               Decision.HeapVerdict hv, Warmup.Result warm,
                                               Map<String, Object> thresholds, double tTrigger) {
        Map<String, Object> j = Json.obj();
        j.put("run_id", b.runId);
        j.put("block_id", b.runId);   // блок задаётся оркестратором (§20.2)
        j.put("scenario_class", b.scenarioClass);
        j.put("scenario_label", b.scenarioType);
        j.put("t_interval", new double[]{warm.tw, b.tEnd});
        j.put("S_g1", g1.verdictScore);
        j.put("S_g1_obs", g1.sG1Obs);
        j.put("S_g1_ref", g1.sG1Ref);
        j.put("score_basis", g1.scoreBasis);
        j.put("exposure_status", g1.exposureStatus);
        j.put("verdict_eligible", g1.verdictEligible);
        j.put("S_g2", g2.sG2);
        double M = Math.max(orN(g1.verdictScore), orN(g2.sG2));
        double m = Math.min(orN(g1.verdictScore), orN(g2.sG2));
        j.put("M", M);
        j.put("m", m);
        j.put("F0", agg.f0);
        j.put("F1", agg.f1);
        j.put("F2", agg.f2);
        j.put("F3", agg.f3);
        j.put("k", agg.k);
        j.put("G1_valid", "VALID".equals(g1.status) || "DEGRADED".equals(g1.status));
        j.put("G2_valid", "VALID".equals(g2.status) || "DEGRADED".equals(g2.status));
        j.put("G1_zone", cal.zone);
        j.put("G1_series_priority", g1.seriesPriority);
        j.put("boost_allowed", agg.boostAllowed);
        j.put("no_boost_reason", agg.noBoostReason);
        double[] ts = operatorThresholds(p, thresholds);
        j.put("thresholds", thresholdMap(ts));
        Map<String, Object> vo = Json.obj();
        vo.put("F0", Decision.verdictFromScore(agg.f0, hv.k, ts[0], capsOf(g1, g2, warm)));
        vo.put("F1", Decision.verdictFromScore(agg.f1, hv.k, ts[1], capsOf(g1, g2, warm)));
        vo.put("F2", Decision.verdictFromScore(agg.f2, hv.k, ts[2], capsOf(g1, g2, warm)));
        vo.put("F3", Decision.verdictFromScore(agg.f3, hv.k, ts[3], capsOf(g1, g2, warm)));
        j.put("verdict_F0", vo.get("F0"));
        j.put("verdict_F1", vo.get("F1"));
        j.put("verdict_F2", vo.get("F2"));
        j.put("verdict_F3", vo.get("F3"));
        j.put("verdict_active", hv.verdict);
        return j;
    }

    private static double orN(double v) {
        return Double.isNaN(v) ? 0.0 : v;
    }
}
