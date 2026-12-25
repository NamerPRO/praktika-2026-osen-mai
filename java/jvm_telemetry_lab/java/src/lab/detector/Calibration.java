package lab.detector;

import java.util.ArrayList;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;

import lab.common.Json;
import lab.common.Stats;

/**
 * Калибровка L1/L2 (Final2.md §13). Реализованы:
 * <ul>
 *   <li>единица калибровки — блок; δ<sup>(b)</sup> = max по записям блока,
 *       δ<sup>(r)</sup> = |b_H|·T_obs / H_max^R (§13.2);</li>
 *   <li>оценка ν̂ (§13.3): максимум при J_blocks ≥ 3, иначе дефолт 0.02 с
 *       {@code CALIBRATION_SKIPPED};</li>
 *   <li>зоны I/II/III и совместная процедура (ν, γ) (§13.5);</li>
 *   <li>покрытие P(ν̂ ≥ q_p) = 1 − p^{J_blocks} (§13.3).</li>
 * </ul>
 */
public final class Calibration {

    /** Одна запись K1 (или блок K2), поданная на вход калибровки. */
    public static final class Record {
        public String blockId = "default";
        public double bH;            // MiB/s
        public double tObs;          // s
        public double hMaxR;         // MiB
        public int nRecordsInBlock = 1;
        public double tDurFix;       // s, паспортная длина записи блока

        public static Record of(String block, double bH, double tObs, double hMax) {
            Record r = new Record();
            r.blockId = block;
            r.bH = bH;
            r.tObs = tObs;
            r.hMaxR = hMax;
            return r;
        }

        double delta() {
            if (hMaxR <= 0 || Double.isNaN(bH) || Double.isNaN(tObs)) {
                return Double.NaN;
            }
            return Math.abs(bH) * tObs / hMaxR;
        }
    }

    public static final class Result {
        public int jBlocks;
        public String calibStatus = "CALIBRATION_SKIPPED";
        public double nuHat = Double.NaN;
        public String zone = "SKIPPED";     // I | II | III | SKIPPED
        public double nu;
        public double gamma;
        public boolean g1ConfirmedCalibrated;   // участвует ли G1 в k (§5.3)
        public boolean g1Preliminary;           // зона II / SKIPPED
        public boolean g1Excluded;              // зона III
        public final List<String> labels = new ArrayList<>();
        public final List<Object> blocks = Json.arr();   // блоковые δ для отчёта
        public double coverageThreshold;        // p*(J) = 0.1^(1/J)
        public String coverageNote;

        public Map<String, Object> toJson() {
            Map<String, Object> m = Json.obj();
            m.put("jBlocks", jBlocks);
            m.put("calibStatus", calibStatus);
            m.put("nuHat", nuHat);
            m.put("zone", zone);
            m.put("nu", nu);
            m.put("gamma", gamma);
            m.put("g1ConfirmedCalibrated", g1ConfirmedCalibrated);
            m.put("g1Preliminary", g1Preliminary);
            m.put("g1Excluded", g1Excluded);
            m.put("coverageThreshold", coverageThreshold);
            m.put("coverageNote", coverageNote);
            m.put("blocks", blocks);
            m.put("labels", new ArrayList<Object>(labels));
            return m;
        }
    }

    public static Result compute(List<Record> k1, List<Double> k2LeakRatios, Params p) {
        Result r = new Result();

        // Блоковые максимумы
        Map<String, Double> blockMax = new LinkedHashMap<>();
        int distinctExposures = 0;
        Map<String, Integer> exposureKey = new LinkedHashMap<>();
        if (k1 != null) {
            for (Record rec : k1) {
                double d = rec.delta();
                if (Double.isNaN(d)) {
                    continue;
                }
                blockMax.merge(rec.blockId, d, Math::max);
                String key = rec.nRecordsInBlock + "x" + Math.round(rec.tDurFix);
                if (!exposureKey.containsKey(key)) {
                    exposureKey.put(key, exposureKey.size());
                }
                distinctExposures = exposureKey.size();
            }
        }
        r.jBlocks = blockMax.size();
        for (Map.Entry<String, Double> e : blockMax.entrySet()) {
            Map<String, Object> bm = Json.obj();
            bm.put("blockId", e.getKey());
            bm.put("delta", e.getValue());
            r.blocks.add(bm);
        }

        if (r.jBlocks >= 3) {
            double max = 0;
            for (double v : blockMax.values()) {
                max = Math.max(max, v);
            }
            r.nuHat = max;
            r.calibStatus = "CALIBRATED_EMPIRICAL_MAX";
        } else {
            r.nuHat = 0.02;                       // §13.3 дефолт
            r.calibStatus = "CALIBRATION_SKIPPED";
            r.labels.add("G1_UNCALIBRATED_DEFAULTS");
        }
        r.coverageThreshold = r.jBlocks > 0 ? Math.pow(0.1, 1.0 / r.jBlocks) : Double.NaN;
        r.coverageNote = "P(nuHat>=q_p)=1-p^J; p*(J)=0.1^(1/J). Условно на iid-блоки "
                + "одной экспозиции (§13.2/13.3).";
        if (distinctExposures > 1) {
            r.labels.add("EXPOSURE_MIXED");
        }

        // Зоны §13.5
        double gammaMax = p.gammaMax;
        if ("CALIBRATION_SKIPPED".equals(r.calibStatus)) {
            r.zone = "SKIPPED";
            r.nu = 0.02;
            r.gamma = p.gamma;
            r.g1ConfirmedCalibrated = false;
            r.g1Preliminary = true;
        } else if (r.nuHat <= gammaMax / 3.0) {
            r.zone = "I";
            double nu = r.nuHat;
            if (!(nu > 0)) {
                nu = Math.max(p.nuMin, 1e-6);
                r.labels.add("NU_FLOOR_APPLIED");
            }
            r.nu = nu;
            double gammaCand = 3.0 * nu;
            if (k2LeakRatios != null && !k2LeakRatios.isEmpty()) {
                double[] a = new double[k2LeakRatios.size()];
                for (int i = 0; i < a.length; i++) {
                    a[i] = k2LeakRatios.get(i);
                }
                gammaCand = Math.max(gammaCand, Stats.quantile7(a, 0.25));
            }
            double g = Stats.clip(gammaCand, p.gammaMin, gammaMax);
            if (!(g > nu)) {
                g = Math.min(gammaMax, Math.max(nu * 3.0, p.gammaMin));
                r.labels.add("GAMMA_FLOOR_APPLIED");
            }
            r.gamma = g;
            r.g1ConfirmedCalibrated = true;
        } else if (r.nuHat < gammaMax) {
            r.zone = "II";
            double nu = r.nuHat > 0 ? r.nuHat : Math.max(p.nuMin, 1e-6);
            r.nu = nu;
            r.gamma = gammaMax;
            r.g1ConfirmedCalibrated = false;
            r.g1Preliminary = true;
            r.labels.add("G1_WEAK_SEPARATION");
        } else {
            r.zone = "III";
            r.nu = Double.NaN;
            r.gamma = Double.NaN;
            r.g1ConfirmedCalibrated = false;
            r.g1Excluded = true;
            r.calibStatus = "CALIBRATION_INFEASIBLE";
            r.labels.add("G1_UNCALIBRATED_EXCLUDED");
        }
        return r;
    }
}
