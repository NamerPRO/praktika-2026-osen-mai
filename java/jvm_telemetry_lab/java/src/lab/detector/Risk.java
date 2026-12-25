package lab.detector;

import java.util.Map;

import lab.common.Json;
import lab.common.Stats;

/**
 * Прогноз исчерпания {@code T_OOM} (Final2.md §12) — независимый результат.
 * Шесть состояний, сообщаемый период и пометка ускорения/замедления.
 */
public final class Risk {

    public static final class SeriesRisk {
        public String state = "INSUFFICIENT_DATA";
        public int n;
        public double bGlobal = Double.NaN;
        public double bRecent = Double.NaN;
        public double tOomSec = Double.NaN;
        public int recentPoints;
        public double vDiff = Double.NaN;
        public String trendLabel = null;
        public boolean withinHorizon;
        public boolean urgent;

        public Map<String, Object> toJson() {
            Map<String, Object> m = Json.obj();
            m.put("state", state);
            m.put("n", n);
            m.put("b_global", bGlobal);
            m.put("b_recent", bRecent);
            m.put("T_OOM_sec", tOomSec);
            m.put("recentPoints", recentPoints);
            m.put("V_diff", vDiff);
            m.put("trendLabel", trendLabel);
            m.put("withinHorizon", withinHorizon);
            m.put("urgent", urgent);
            return m;
        }
    }

    /**
     * @param t        времена точек
     * @param y        значения ряда
     * @param hasLimit задан ли лимит
     * @param limit    лимит (MiB)
     * @param current  текущее значение (MiB)
     * @param unused   зарезервировано
     * @param committedLagging пометка COMMITTED_LAGGING (§9) — превращает часть
     *                         исходов в FORECAST_UNRELIABLE
     */
    public static SeriesRisk forSeries(double[] t, double[] y, boolean hasLimit,
                                       double limit, double current, Object unused,
                                       boolean committedLagging, Params p) {
        SeriesRisk r = new SeriesRisk();
        r.n = t.length;
        if (hasLimit && !Double.isNaN(limit) && !Double.isNaN(current) && current >= limit) {
            r.state = "LIMIT_REACHED";
            return r;
        }
        if (r.n < 3) {
            r.state = "INSUFFICIENT_DATA";
            return r;
        }
        if (!hasLimit || Double.isNaN(limit) || limit <= 0) {
            r.state = "LIMIT_UNKNOWN";
            return r;
        }
        r.bGlobal = Stats.theilSen(t, y);
        int recent = Math.max(3, (int) Math.ceil(r.n / 4.0));
        r.recentPoints = recent;
        int from = r.n - recent;
        double[] rt = new double[recent];
        double[] ry = new double[recent];
        System.arraycopy(t, from, rt, 0, recent);
        System.arraycopy(y, from, ry, 0, recent);
        r.bRecent = Stats.theilSen(rt, ry);
        r.vDiff = Stats.mad(diffs(t, y));

        boolean posGlobal = r.bGlobal > 0;
        boolean posRecent = r.bRecent > 0;
        if (posGlobal && posRecent) {
            r.state = "FINITE_ESTIMATE";
            r.tOomSec = (limit - current) / r.bRecent;
            double ratio = r.bRecent / r.bGlobal;
            if (ratio < 1.0 / p.kappa) {
                r.trendLabel = "TREND_DECELERATING";
            } else if (ratio > p.kappa) {
                r.trendLabel = "TREND_ACCELERATING";
            }
            if (r.vDiff > p.eta * r.bRecent) {
                r.state = "FORECAST_UNRELIABLE";
            }
        } else if (posGlobal ^ posRecent) {
            r.state = "FORECAST_UNRELIABLE";
        } else {
            r.state = "NO_POSITIVE_TREND";
        }
        if (committedLagging && "FINITE_ESTIMATE".equals(r.state)) {
            r.state = "FORECAST_UNRELIABLE";
        }
        // Флаги отчёта обязаны быть согласованы с состоянием (EXPERIMENT-1.md
        // §3.3, случай BENIGN_098: state=FORECAST_UNRELIABLE, а флаг urgent=true
        // вводил в заблуждение; уровень решения в Decision уже гейтится по
        // FINITE_ESTIMATE — здесь приводим к той же семантике и отчёт).
        if (!Double.isNaN(r.tOomSec) && "FINITE_ESTIMATE".equals(r.state)) {
            r.withinHorizon = r.tOomSec <= p.hRiskHours * 3600.0;
            r.urgent = r.tOomSec <= p.tUrgentHours * 3600.0;
        }
        return r;
    }

    private static double[] diffs(double[] t, double[] y) {
        double[] d = new double[y.length - 1];
        for (int i = 0; i < d.length; i++) {
            d[i] = (y[i + 1] - y[i]) / (t[i + 1] - t[i]);
        }
        return d;
    }
}
