package lab.detector;

import java.util.ArrayList;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;

import lab.common.Json;

/**
 * Параметры детектора (Final2.md §16.1). Все значения по умолчанию — из
 * иллюстративной таблицы спецификации; конфигуратор проверяет ограничения и
 * выдаёт статус {@code THRESHOLD_RANGE_INVALID} при нарушении.
 *
 * <p>Оператор агрегации — {@code F0} по умолчанию (§23: действующий оператор до
 * результатов корпуса).</p>
 */
public final class Params {

    public String operator = "F0";           // F0 | F1 | F2

    // Нормировка и калибровочные пороги (§13.5, §16.1)
    public double nu = 0.02;
    public double gamma = 0.25;
    public double gammaMin = 0.1;
    public double gammaMax = 0.5;
    public double nuMin = 0.005;

    // Достаточность (§3, §6.2)
    public int nMinValid = 5;
    public double tObsMin = 300.0;           // s
    public double tDurFix = 1800.0;          // s (паспортная длина записи, §13.2)

    // v10-A (V10-A-INTEGRATION-SPEC.md). g1Mode=V9 — замороженное поведение.
    public String g1Mode = "V9";             // V9 | V10A
    public double tObsValidMin = 1200.0;     // s; pre-registered exposure gate

    // Инженерные константы (§16.1)
    public double epsFree = 0.05;
    public double epsH = 0.1;
    public double thetaH = 0.004;
    public double epsE = 0.1;

    /**
     * Параметр нормировки-кандидата $S_{g1}^{v2}$ (Final2-fixes-attempt-2..5):
     * знаковое свидетельство $e=\hat\Delta_H/(\gamma H_{\max}-\Delta H_{\min})$
     * переводится $f_a(e)=e/\sqrt{a^2+e^2}$. Кандидат $a=1.5$ (якорная
     * калибровка attempt-2 §A.3: $e=1.296\to0.65$, $e=5.135\to0.96$ ⇒
     * $a=1.52/1.50$). Публикуется рядом со старой нормировкой и ВЕРДИКТ НЕ
     * ВЕДЁТ (заморожен до корпусной калибровки и предрегистрации);
     * окончательное значение $a$ — по корпусу, включая LEAK-прогоны.
     */
    public double sNormA = 1.5;

    // G2 (§7)
    public double deltaW = 60.0;             // s, длина окна G2
    public int minW = 6;
    public int mW = 2;
    public double qFloor = 0.01;
    public double thetaN = 0.1;
    public int nCand = 10;

    // G2 основной индикатор (§7.3)
    public double L21 = 0.05;
    public double U21 = 0.50;
    public double thetaVol = 0.1;
    public double thetaFlat = 0.1;

    // G3 (§8)
    public int kMinG3 = 3;
    public double nu3 = 5e-4;
    public double sigmaMin = 0.5;

    // Прогрев (§4)
    public double deltaWCl = 60.0;           // s
    public double tStable = 300.0;           // s
    public double thetaL = 0.1;
    public double kappaB = 2.0;
    public int sSpike = 1;
    public double tPostMin = 300.0;          // s
    public double tWFrac = 0.1;
    public double tWMin = 120.0;             // s
    public double tJvmMin = 600.0;           // s

    // Сопоставление окон по нагрузке (§11)
    public String loadMode = "ABS_REL";      // ABS_REL | MAD
    public double dAbsRps = 10.0;
    public double dRelRps = 0.1;
    public double dAbsConc = 5.0;
    public double dRelConc = 0.1;
    public double dAbsQueue = 10.0;
    public double dRelQueue = 0.1;
    public double kD = 2.0;
    public double thetaR = 3.5;
    public int minPairs = 5;

    // Решающие пороги (§16.1)
    public double tTrigger = 0.7;
    public double tG = 0.5;
    public double tMeta = 0.7;
    public double deltaT = 0.2;

    // Metaspace (§9)
    public double nuM = 0.02;
    public double gammaM = 0.25;
    public double nuMMin = 0.005;

    // Native (§10)
    public double nuRes = 0.01;
    public double dtResHours = 24.0;
    public double mismatchedTruncationFrac = 0.20;
    public double thetaMatched = 0.0;        // см. SPEC_AMBIGUITIES, #4

    // Риск (§12)
    public double eta = 1.0;
    public double kappa = 3.0;
    public double hRiskHours = 24.0;
    public double tUrgentHours = 1.0;

    // GC-эффективность (§6.5)
    public double kappaA = 2.0;
    public int nAllocMin = 20;
    public double thetaRfreed = 0.5;
    public double tol = 0.05;

    /** Проблемы конфигурации, обнаруженные при валидации (§3, §5.1). */
    public final List<String> configProblems = new ArrayList<>();

    public static Params defaults() {
        return new Params();
    }

    public static Params fromJson(Map<String, Object> m) {
        Params p = new Params();
        if (m == null) {
            return p;
        }
        Map<String, Object> d = m;
        p.operator = Json.str(d, "operator", p.operator);
        p.nu = dbl(d, "nu", p.nu);
        p.gamma = dbl(d, "gamma", p.gamma);
        p.gammaMin = dbl(d, "gammaMin", p.gammaMin);
        p.gammaMax = dbl(d, "gammaMax", p.gammaMax);
        p.nuMin = dbl(d, "nuMin", p.nuMin);
        p.nMinValid = (int) dbl(d, "nMinValid", p.nMinValid);
        p.tObsMin = dbl(d, "tObsMin", p.tObsMin);
        p.tDurFix = dbl(d, "tDurFix", p.tDurFix);
        p.g1Mode = Json.str(d, "g1Mode", p.g1Mode);
        p.tObsValidMin = dbl(d, "tObsValidMin", p.tObsValidMin);
        p.epsFree = dbl(d, "epsFree", p.epsFree);
        p.epsH = dbl(d, "epsH", p.epsH);
        p.sNormA = dbl(d, "sNormA", p.sNormA);
        p.thetaH = dbl(d, "thetaH", p.thetaH);
        p.epsE = dbl(d, "epsE", p.epsE);
        p.deltaW = dbl(d, "deltaW", p.deltaW);
        p.minW = (int) dbl(d, "minW", p.minW);
        p.mW = (int) dbl(d, "mW", p.mW);
        p.qFloor = dbl(d, "qFloor", p.qFloor);
        p.thetaN = dbl(d, "thetaN", p.thetaN);
        p.nCand = (int) dbl(d, "nCand", p.nCand);
        p.L21 = dbl(d, "L21", p.L21);
        p.U21 = dbl(d, "U21", p.U21);
        p.thetaVol = dbl(d, "thetaVol", p.thetaVol);
        p.thetaFlat = dbl(d, "thetaFlat", p.thetaFlat);
        p.kMinG3 = (int) dbl(d, "kMinG3", p.kMinG3);
        p.nu3 = dbl(d, "nu3", p.nu3);
        p.sigmaMin = dbl(d, "sigmaMin", p.sigmaMin);
        p.deltaWCl = dbl(d, "deltaWCl", p.deltaWCl);
        p.tStable = dbl(d, "tStable", p.tStable);
        p.thetaL = dbl(d, "thetaL", p.thetaL);
        p.kappaB = dbl(d, "kappaB", p.kappaB);
        p.sSpike = (int) dbl(d, "sSpike", p.sSpike);
        p.tPostMin = dbl(d, "tPostMin", p.tPostMin);
        p.tWFrac = dbl(d, "tWFrac", p.tWFrac);
        p.tWMin = dbl(d, "tWMin", p.tWMin);
        p.tJvmMin = dbl(d, "tJvmMin", p.tJvmMin);
        p.loadMode = Json.str(d, "loadMode", p.loadMode);
        p.dAbsRps = dbl(d, "dAbsRps", p.dAbsRps);
        p.dRelRps = dbl(d, "dRelRps", p.dRelRps);
        p.dAbsConc = dbl(d, "dAbsConc", p.dAbsConc);
        p.dRelConc = dbl(d, "dRelConc", p.dRelConc);
        p.dAbsQueue = dbl(d, "dAbsQueue", p.dAbsQueue);
        p.dRelQueue = dbl(d, "dRelQueue", p.dRelQueue);
        p.kD = dbl(d, "kD", p.kD);
        p.thetaR = dbl(d, "thetaR", p.thetaR);
        p.minPairs = (int) dbl(d, "minPairs", p.minPairs);
        p.tTrigger = dbl(d, "tTrigger", p.tTrigger);
        p.tG = dbl(d, "tG", p.tG);
        p.tMeta = dbl(d, "tMeta", p.tMeta);
        p.deltaT = dbl(d, "deltaT", p.deltaT);
        p.nuM = dbl(d, "nuM", p.nuM);
        p.gammaM = dbl(d, "gammaM", p.gammaM);
        p.nuMMin = dbl(d, "nuMMin", p.nuMMin);
        p.nuRes = dbl(d, "nuRes", p.nuRes);
        p.dtResHours = dbl(d, "dtResHours", p.dtResHours);
        p.mismatchedTruncationFrac = dbl(d, "mismatchedTruncationFrac", p.mismatchedTruncationFrac);
        p.thetaMatched = dbl(d, "thetaMatched", p.thetaMatched);
        p.eta = dbl(d, "eta", p.eta);
        p.kappa = dbl(d, "kappa", p.kappa);
        p.hRiskHours = dbl(d, "hRiskHours", p.hRiskHours);
        p.tUrgentHours = dbl(d, "tUrgentHours", p.tUrgentHours);
        p.kappaA = dbl(d, "kappaA", p.kappaA);
        p.nAllocMin = (int) dbl(d, "nAllocMin", p.nAllocMin);
        p.thetaRfreed = dbl(d, "thetaRfreed", p.thetaRfreed);
        p.tol = dbl(d, "tol", p.tol);
        p.validate();
        return p;
    }

    /**
     * Проверка ограничений §5.1 и §16.1. Нарушения не бросают исключение сразу —
     * они копятся в {@link #configProblems}, и вызывающий код публикует статус
     * {@code THRESHOLD_RANGE_INVALID} (§3), не подменяя данные.
     */
    public void validate() {
        configProblems.clear();
        if (!(L21 < U21)) {
            configProblems.add("THRESHOLD_RANGE_INVALID:L21>=U21");
        }
        if (!(0.0 < nu && nu <= 1.0)) {
            configProblems.add("THRESHOLD_RANGE_INVALID:nu");
        }
        if (!(nu < gamma && gamma <= gammaMax)) {
            configProblems.add("THRESHOLD_RANGE_INVALID:nu>=gamma");
        }
        if (!(tG < tTrigger)) {
            configProblems.add("THRESHOLD_RANGE_INVALID:Tg>=Ttrigger");
        }
        if (!(gammaMin < gammaMax)) {
            configProblems.add("THRESHOLD_RANGE_INVALID:gammaMin>=gammaMax");
        }
        if (!(0 < minW)) {
            configProblems.add("THRESHOLD_RANGE_INVALID:minW");
        }
        if (!(thetaH > 0) || !(0 < epsH && epsH < 1) || !(0 < epsFree && epsFree < 1)) {
            configProblems.add("THRESHOLD_RANGE_INVALID:epsilons");
        }
        if (!(tObsMin > 0) || !(tDurFix > 0)) {
            configProblems.add("THRESHOLD_RANGE_INVALID:durations");
        }
        if (!"V9".equals(g1Mode) && !"V10A".equals(g1Mode)) {
            configProblems.add("THRESHOLD_RANGE_INVALID:g1Mode");
        }
        if ("V10A".equals(g1Mode) && Math.abs(tDurFix - 1800.0) > 1e-9) {
            configProblems.add("THRESHOLD_RANGE_INVALID:tDurFix");
        }
        if (!(tObsValidMin >= tObsMin)) {
            configProblems.add("THRESHOLD_RANGE_INVALID:tObsValidMin");
        }
        if ("V10A".equals(g1Mode) && !(tObsValidMin <= tDurFix)) {
            configProblems.add("THRESHOLD_RANGE_INVALID:tObsValidMin");
        }
        if (!(0 < tol && tol < 1)) {
            configProblems.add("THRESHOLD_RANGE_INVALID:tol");
        }
        if (!(sNormA > 0)) {
            configProblems.add("THRESHOLD_RANGE_INVALID:sNormA");
        }
        if (!(kappa > 1)) {
            configProblems.add("THRESHOLD_RANGE_INVALID:kappa");
        }
        if (!"F0".equals(operator) && !"F1".equals(operator) && !"F2".equals(operator)) {
            configProblems.add("THRESHOLD_RANGE_INVALID:operator");
        }
    }

    private static double dbl(Map<String, Object> m, String k, double d) {
        Double v = Json.dbl(m, k, null);
        return v == null ? d : v;
    }

    public Map<String, Object> toJson() {
        Map<String, Object> m = Json.obj();
        m.put("operator", operator);
        m.put("nu", nu);
        m.put("gamma", gamma);
        m.put("gammaMin", gammaMin);
        m.put("gammaMax", gammaMax);
        m.put("nuMin", nuMin);
        m.put("nMinValid", nMinValid);
        m.put("tObsMin", tObsMin);
        m.put("tDurFix", tDurFix);
        m.put("g1Mode", g1Mode);
        m.put("tObsValidMin", tObsValidMin);
        m.put("epsFree", epsFree);
        m.put("epsH", epsH);
        m.put("sNormA", sNormA);
        m.put("thetaH", thetaH);
        m.put("epsE", epsE);
        m.put("deltaW", deltaW);
        m.put("minW", minW);
        m.put("mW", mW);
        m.put("qFloor", qFloor);
        m.put("thetaN", thetaN);
        m.put("nCand", nCand);
        m.put("L21", L21);
        m.put("U21", U21);
        m.put("thetaVol", thetaVol);
        m.put("thetaFlat", thetaFlat);
        m.put("kMinG3", kMinG3);
        m.put("nu3", nu3);
        m.put("sigmaMin", sigmaMin);
        m.put("deltaWCl", deltaWCl);
        m.put("tStable", tStable);
        m.put("thetaL", thetaL);
        m.put("kappaB", kappaB);
        m.put("sSpike", sSpike);
        m.put("tPostMin", tPostMin);
        m.put("tWFrac", tWFrac);
        m.put("tWMin", tWMin);
        m.put("tJvmMin", tJvmMin);
        m.put("loadMode", loadMode);
        m.put("kD", kD);
        m.put("thetaR", thetaR);
        m.put("minPairs", minPairs);
        m.put("tTrigger", tTrigger);
        m.put("tG", tG);
        m.put("tMeta", tMeta);
        m.put("deltaT", deltaT);
        m.put("nuM", nuM);
        m.put("gammaM", gammaM);
        m.put("nuMMin", nuMMin);
        m.put("nuRes", nuRes);
        m.put("dtResHours", dtResHours);
        m.put("thetaMatched", thetaMatched);
        m.put("eta", eta);
        m.put("kappa", kappa);
        m.put("hRiskHours", hRiskHours);
        m.put("tUrgentHours", tUrgentHours);
        m.put("kappaA", kappaA);
        m.put("nAllocMin", nAllocMin);
        m.put("thetaRfreed", thetaRfreed);
        m.put("tol", tol);
        if (!configProblems.isEmpty()) {
            List<Object> cp = Json.arr();
            cp.addAll(configProblems);
            m.put("configProblems", cp);
        }
        return m;
    }
}
