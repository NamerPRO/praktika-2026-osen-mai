package lab.detector;

import java.util.Map;

import lab.common.Json;

/**
 * Агрегация каналов и семейство операторов {@code F_λ} (Final2.md §5.3, леммы §5.5).
 * Действующий оператор — {@code F0}; {@code F1}/{@code F2} — кандидаты §20.
 * Усиление допускается только при подтверждённой калибровке обоих каналов и
 * серии G1 приоритета 1; иначе применяется {@code F0} с маркером
 * {@code NO_BOOST_<причина>}.
 */
public final class Aggregate {

    public static final class Result {
        public double sg1 = Double.NaN;
        public double sg1Obs = Double.NaN;
        public double sg1Ref = Double.NaN;
        public String scoreBasis = null;
        public String g1ExposureStatus = null;
        public boolean g1VerdictEligible = true;
        public double sg2 = Double.NaN;
        public double sg1Proj = Double.NaN;
        public double f0 = Double.NaN;
        public double f1 = Double.NaN;
        public double f2 = Double.NaN;
        public double f3 = Double.NaN;
        public double sHeap = Double.NaN;
        public int k;
        public String operatorUsed = "F0";
        public boolean boostAllowed;
        public String noBoostReason = null;
        public double delta1 = Double.NaN;
        public double delta2 = Double.NaN;
        public double delta12 = Double.NaN;
        public final java.util.List<String> labels = new java.util.ArrayList<>();

        public Map<String, Object> toJson() {
            Map<String, Object> m = Json.obj();
            m.put("S_g1", sg1);
            m.put("S_g1_obs", sg1Obs);
            m.put("S_g1_ref", sg1Ref);
            m.put("scoreBasis", scoreBasis);
            m.put("g1ExposureStatus", g1ExposureStatus);
            m.put("g1VerdictEligible", g1VerdictEligible);
            m.put("S_g2", sg2);
            m.put("S_g1_proj", sg1Proj);
            m.put("F0", f0);
            m.put("F1", f1);
            m.put("F2", f2);
            m.put("F3", f3);
            m.put("S_heap", sHeap);
            m.put("k", k);
            m.put("operatorUsed", operatorUsed);
            m.put("boostAllowed", boostAllowed);
            m.put("noBoostReason", noBoostReason);
            m.put("delta1_F1_F0", delta1);
            m.put("delta2_F2_F0", delta2);
            m.put("delta12_F1_F2", delta12);
            m.put("labels", new java.util.ArrayList<Object>(labels));
            return m;
        }
    }

    public static double f0(double x, double y) {
        return Math.max(x, y);
    }

    public static double f1(double x, double y) {
        double M = Math.max(x, y);
        double m = Math.min(x, y);
        return M + Math.sqrt(M * m) * m * (1 - M);
    }

    public static double f2(double x, double y) {
        double M = Math.max(x, y);
        double m = Math.min(x, y);
        return M + m * m * (1 - M);
    }

    /**
     * F3 — гармонический вес (§5.3: отклонён как оператор по умолчанию,
     * F3 ≤ F2 поточечно; РАЗМОРОЗКА-1: считается и публикуется для
     * сравнения «кто лучше», в вердикт не идёт).
     */
    public static double f3(double x, double y) {
        double M = Math.max(x, y);
        double m = Math.min(x, y);
        double sum = x + y;
        double lh = sum > 0 ? x * y / sum : 0;
        return M + lh * m * (1 - M);
    }

    public static double apply(String op, double x, double y) {
        switch (op) {
            case "F1": return f1(x, y);
            case "F2": return f2(x, y);
            default: return f0(x, y);
        }
    }

    /** m₁*(M;T) — минимальный второй канал для F1 (§5.5). */
    public static double m1star(double M, double T) {
        if (M <= 0 || M >= 1 || T < M) {
            return Double.NaN;
        }
        double v = (T - M) / (Math.sqrt(M) * (1 - M));
        return Math.pow(v, 2.0 / 3.0);
    }

    /** m₂*(M;T) для F2 (§5.5). */
    public static double m2star(double M, double T) {
        if (M >= 1 || T < M) {
            return Double.NaN;
        }
        return Math.sqrt((T - M) / (1 - M));
    }

    /** M*(T) — корень M²(1−M) = T−M (бисекция, детерминированная). */
    public static double mStarRoot(double T) {
        double lo = 0.0;
        double hi = 1.0;
        for (int i = 0; i < 200; i++) {
            double mid = 0.5 * (lo + hi);
            double val = mid * mid * (1 - mid) - (T - mid);
            if (val > 0) {
                hi = mid;
            } else {
                lo = mid;
            }
        }
        return 0.5 * (lo + hi);
    }

    /**
     * @param g1Available статус G1 ∈ {VALID, DEGRADED} и канал не исключён зоной III
     * @param g2Available статус G2 ∈ {VALID, DEGRADED}
     */
    public static Result compute(Params p, Calibration.Result cal, G1.Result g1, G2.Result g2,
                                 boolean g1Available, boolean g2Available) {
        Result r = new Result();
        r.operatorUsed = p.operator;
        // Зона III исключает G1 из агрегации (§13.6): даже если вызывающий код
        // передал формально доступный канал, он не должен попасть в F0/F1/F2.
        boolean g1Use = g1Available && !cal.g1Excluded;
        // РАЗМОРОЗКА-1: S_g1 теперь знаковая (f_a) — в семейство операторов
        // уходит ПОЛОЖИТЕЛЬНАЯ проекция (attempt-2 §2.7: спад не занижает
        // триггер; семейство F определено на [0,1]). Сырые значения
        // публикуются рядом (S_g1, S_g1_proj).
        double xRaw = g1Use ? g1.verdictScore : Double.NaN;
        double y = g2Available ? g2.sG2 : Double.NaN;
        double x = Double.isNaN(xRaw) ? Double.NaN : Math.max(xRaw, 0.0);
        if (!Double.isNaN(y)) {
            y = Math.max(y, 0.0);
        }
        r.sg1 = xRaw;
        r.sg1Obs = g1Use ? g1.sG1Obs : Double.NaN;
        r.sg1Ref = g1Use ? g1.sG1Ref : Double.NaN;
        r.scoreBasis = g1 == null ? null : g1.scoreBasis;
        r.g1ExposureStatus = g1 == null ? null : g1.exposureStatus;
        r.g1VerdictEligible = g1 == null || g1.verdictEligible;
        r.sg2 = g2Available ? g2.sG2 : Double.NaN;
        r.sg1Proj = x;

        boolean both = g1Use && g2Available
                && !Double.isNaN(x) && !Double.isNaN(y);

        // Условия усиления (§5.3).
        boolean boost = false;
        String reason = null;
        if (cal.g1Excluded) {
            reason = "G1_EXCLUDED";
        } else if (!both) {
            reason = "SINGLE_OR_UNAVAILABLE_CHANNEL";
        } else if (!cal.g1ConfirmedCalibrated) {
            reason = "G1_NOT_CONFIRMED_CALIBRATED";
        } else if (g1.seriesPriority != 1) {
            reason = "G1_SERIES_PRIORITY_" + g1.seriesPriority;
        } else if ("CALIBRATION_SKIPPED".equals(cal.calibStatus)) {
            reason = "CALIBRATION_SKIPPED";
        } else {
            boost = true;
        }
        r.boostAllowed = boost;

        if (both) {
            r.f0 = f0(x, y);
            r.f1 = f1(x, y);
            r.f2 = f2(x, y);
            r.f3 = f3(x, y);
            r.delta1 = r.f1 - r.f0;
            r.delta2 = r.f2 - r.f0;
            r.delta12 = r.f1 - r.f2;
            double chosen = apply(boost ? p.operator : "F0", x, y);
            r.sHeap = chosen;
            if (!boost) {
                r.noBoostReason = "NO_BOOST_" + reason;
                r.operatorUsed = "F0";
            }
        } else if (g1Use && !Double.isNaN(x)) {
            r.sHeap = x;
            r.f0 = x;
            r.f1 = x;
            r.f2 = x;
            r.f3 = x;
            r.noBoostReason = "NO_BOOST_" + reason;
            r.operatorUsed = "F0";
        } else if (g2Available && !Double.isNaN(y)) {
            r.sHeap = y;
            r.f0 = y;
            r.f1 = y;
            r.f2 = y;
            r.f3 = y;
            r.noBoostReason = "NO_BOOST_" + reason;
            r.operatorUsed = "F0";
        }

        // k — число согласующихся подтверждённо откалиброванных групп (§5.3).
        int k = 0;
        if (g1Use && !Double.isNaN(x) && cal.g1ConfirmedCalibrated && x >= p.tG) {
            k++;
        }
        if (g2Available && !Double.isNaN(y) && y >= p.tG) {
            k++;   // G2 всегда подтверждённо откалиброван (глобальные пороги K2)
        }
        r.k = k;
        return r;
    }
}
