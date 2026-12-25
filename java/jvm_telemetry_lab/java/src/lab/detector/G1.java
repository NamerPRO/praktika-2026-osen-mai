package lab.detector;

import java.util.ArrayList;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;

import lab.common.Json;
import lab.common.Stats;

/**
 * Канал G1 — динамика live set (Final2.md §3, §6). Серия одного типа GC,
 * Theil–Sen по used-куче, нормирование f1 (§6.2), флаги (§6.3–§6.5).
 */
public final class G1 {

    public static final class Result {
        public String status = "UNAVAILABLE";      // VALID|DEGRADED|INSUFFICIENT|UNAVAILABLE|UNCERTAIN
        public int seriesPriority = 0;             // 1..3
        public String seriesType = null;           // MAJOR_HEAP | OLD_GEN | YOUNG_HEAP
        public int nGc;
        public double tObs = Double.NaN;
        public double bH = Double.NaN;
        public double deltaHatH = Double.NaN;
        public double hMaxR = Double.NaN;
        public double deltaHMin = Double.NaN;
        public double hFreeE = Double.NaN;
        public boolean headroomFallback;
        public double f1 = Double.NaN;
        public double sG1 = Double.NaN;
        /**
         * Нормировка-кандидат v2 (Final2-fixes-attempt-2..5), ВЕРДИКТ НЕ ВЕДЁТ:
         * $e=\hat\Delta_H/(\gamma H_{\max}-\Delta H_{\min})$ — знаковое
         * свидетельство (пол $\Delta H_{\min}$ из числителя убран и учитывается
         * классификацией CI-состояний); $S^{v2}=f_a(e)=e/\sqrt{a^2+e^2}$,
         * $a$ = {@code Params.sNormA} (кандидат 1.5). Публикуется рядом со
         * старой $S_{g1}$ до корпусной калибровки и предрегистрации.
         */
        public double eG1 = Double.NaN;
        public double sG1v2 = Double.NaN;
        /** РАЗМОРОЗКА-1: вердикт теперь ведёт S_v2 (знаковая f_a). */
        public double sG1VerdictDriver = Double.NaN;

        // --- v10-A contract (V10-A-INTEGRATION-SPEC.md) ----------------------
        public String g1Mode = "V9";              // V9 | V10A
        public String scoreBasis = "OBS";          // OBS | REF_1800
        public double verdictScore = Double.NaN;   // input to Aggregate
        public double sG1Obs = Double.NaN;         // bH * tObs
        public double sG1Ref = Double.NaN;         // bH * tDurFix
        public double deltaHatRef = Double.NaN;
        public double eG1Ref = Double.NaN;
        public double sRefLo = Double.NaN;
        public double sRefHi = Double.NaN;
        public double extrapolationFactor = Double.NaN;
        public String exposureStatus = "NOT_APPLICABLE";
        public String exposureReason = null;
        public String trendUncertainty = "NOT_APPLICABLE";
        public String trendUncertaintyReason = null;
        public boolean verdictEligible = true;
        public boolean ciAutocorrSuspect;

        public boolean shortObs;
        public double vDiff = Double.NaN;
        public double phiFree = Double.NaN;
        public boolean capacityPressure;
        public double bOld = Double.NaN;
        public boolean oldGenGrowing;
        public double sigmaOld = Double.NaN;
        public double pAvg = Double.NaN;
        public String gcFreedFlag = "GC_FLAG_NOT_EVALUATED";
        public double gcFreedRatio = Double.NaN;
        public int gcPairs;
        public LoadMatcher.Result matchedLoad;
        public double dMatched = Double.NaN;
        /** Q (ЭКСПЕРИМЕНТ, РАЗМОРОЗКА-1): достоверность оценки тренда —
         *  только публикация, в решения НЕ идёт (UNFREEZE-1.md). */
        public int qCollapsed;
        public int qDiscordant;
        public double qPhi1 = Double.NaN;
        public double qInflate = Double.NaN;
        public double qBL = Double.NaN;
        public double qBU = Double.NaN;
        public String qState = "NOT_COMPUTED";
        public double qMaxGapSec = Double.NaN;
        public final List<String> labels = new ArrayList<>();
        public final List<String> notes = new ArrayList<>();
        public List<Bundle.GcEvent> selected = new ArrayList<>();
        public final List<Object> flags = Json.arr();

        public Map<String, Object> toJson() {
            Map<String, Object> m = Json.obj();
            m.put("status", status);
            m.put("seriesPriority", seriesPriority);
            m.put("seriesType", seriesType);
            m.put("nGc", nGc);
            m.put("tObs", tObs);
            m.put("bH", bH);
            m.put("deltaHatH", deltaHatH);
            m.put("hMaxR", hMaxR);
            m.put("deltaHMin", deltaHMin);
            m.put("hFreeE", hFreeE);
            m.put("headroomFallback", headroomFallback);
            m.put("f1", f1);
            m.put("S_g1", sG1);
            m.put("e_g1", eG1);
            m.put("S_g1_v2", sG1v2);
            m.put("g1Mode", g1Mode);
            m.put("scoreBasis", scoreBasis);
            m.put("verdictScore", verdictScore);
            m.put("S_g1_obs", sG1Obs);
            m.put("S_g1_ref", sG1Ref);
            m.put("S_g1_ref_lo", sRefLo);
            m.put("S_g1_ref_hi", sRefHi);
            m.put("deltaHatRef", deltaHatRef);
            m.put("e_g1_ref", eG1Ref);
            m.put("exposureStatus", exposureStatus);
            m.put("exposureReason", exposureReason);
            m.put("extrapolationFactor", extrapolationFactor);
            m.put("verdictEligible", verdictEligible);
            m.put("trendUncertainty", trendUncertainty);
            m.put("trendUncertaintyReason", trendUncertaintyReason);
            m.put("ciAutocorrSuspect", ciAutocorrSuspect);
            Map<String, Object> q = Json.obj();
            q.put("experimental", true);
            q.put("meaning", "достоверность оценки тренда по имеющимся наблюдениям; в решения не идёт");
            q.put("n", nGc);
            q.put("tObs", tObs);
            q.put("maxGapSec", qMaxGapSec);
            q.put("phi1", qPhi1);
            q.put("inflate", qInflate);
            q.put("ciBL", qBL);
            q.put("ciBU", qBU);
            q.put("ciState", qState);
            q.put("ciAutocorrSuspect", ciAutocorrSuspect);
            q.put("usedAsGate", false);
            q.put("collapsed", qCollapsed);
            q.put("discordant", qDiscordant);
            m.put("Q", q);
            m.put("shortObs", shortObs);
            m.put("V_diff", vDiff);
            m.put("phiFree", phiFree);
            m.put("capacityPressure", capacityPressure);
            m.put("bOld", bOld);
            m.put("oldGenGrowing", oldGenGrowing);
            m.put("sigmaOld", sigmaOld);
            m.put("pAvg", pAvg);
            m.put("gcFreedFlag", gcFreedFlag);
            m.put("gcFreedRatio", gcFreedRatio);
            m.put("gcPairs", gcPairs);
            m.put("dMatched", dMatched);
            m.put("matchedLoad", matchedLoad == null ? null : matchedLoad.toJson());
            m.put("labels", new ArrayList<Object>(labels));
            m.put("notes", new ArrayList<Object>(notes));
            List<Object> pts = Json.arr();
            for (Bundle.GcEvent e : selected) {
                Map<String, Object> p = Json.obj();
                p.put("t", e.t());
                p.put("heapUsedMiB", e.heapUsedMiB());
                pts.add(p);
            }
            m.put("series", pts);
            return m;
        }
    }

    public static boolean isMajor(String name) {
        if (name == null) {
            return false;
        }
        // РАЗМОРОЗКА-1 (UNFREEZE-1.md): mixed-GC (G1Old) ИСКЛЮЧЁН из приоритетной
        // серии — его «After GC» heapUsed содержит неэвакуированный young и
        // несопоставим с post-Full (attempt-2 §E, attempt-5 §3.2: 5/9 cache-FP
        // v3 исчезали уже на одном этом исправлении). Old-серия доступна как
        // фолбэк через oldUsedMiB (приоритет 2), young — приоритет 3.
        String n = name.toLowerCase();
        return n.contains("marksweep") || n.contains("full")
                || n.contains("compact") || n.contains("major");
    }

    public static boolean isYoung(String name) {
        if (name == null) {
            return false;
        }
        String n = name.toLowerCase();
        return n.contains("young") || n.contains("scavenge") || n.contains("copy")
                || n.contains("parnew") || n.contains("eden") || n.contains("g1 new");
    }

    /**
     * Дедуп событий одного измерения (РАЗМОРОЗКА-1): события ближе
     * {@code DEDUP_DT} считаются одной логической инспекцией — остаётся
     * последнее значение. Расхождение значений в кластере сверх
     * {@code DISCORDANT_MIB} помечается (счётчик + метка), молча информация
     * не теряется.
     */
    private static final double DEDUP_DT = 1.0;
    private static final double DISCORDANT_MIB = 0.5;

    private static List<Bundle.GcEvent> dedup(List<Bundle.GcEvent> in, Result r) {
        if (in.size() < 2) {
            return in;
        }
        List<Bundle.GcEvent> out = new ArrayList<>();
        for (Bundle.GcEvent e : in) {
            if (!out.isEmpty() && e.t() - out.get(out.size() - 1).t() <= DEDUP_DT) {
                Bundle.GcEvent prev = out.get(out.size() - 1);
                if (Math.abs(e.heapUsedMiB() - prev.heapUsedMiB()) > DISCORDANT_MIB) {
                    r.qDiscordant++;
                    if (!r.labels.contains("COLLAPSE_DISCORDANT")) {
                        r.labels.add("COLLAPSE_DISCORDANT");
                    }
                }
                r.qCollapsed++;
                out.set(out.size() - 1, e);   // остаётся последнее значение
            } else {
                out.add(e);
            }
        }
        return out;
    }

    public static Result compute(Bundle b, Params p, Warmup.Result warm) {
        Result r = new Result();
        r.g1Mode = "V9";
        r.scoreBasis = "OBS";
        double tw = warm.tw;

        if (b.gc.isEmpty()) {
            r.status = "UNAVAILABLE";
            r.labels.add("NO_GC_EVENTS");
            return r;
        }

        // Собираем кандидатные серии по приоритетам (§6.1; РАЗМОРОЗКА-1:
        // приоритетная серия — только Full/major, mixed исключён; события
        // одного инспекционного момента (dt <= 1 c) схлопываются в одну
        // точку — остаётся последнее значение, расхождение > 0.5 МиБ
        // помечается COLLAPSE_DISCORDANT, информация молча не теряется).
        List<Bundle.GcEvent> after = new ArrayList<>();
        for (Bundle.GcEvent e : b.gc) {
            if (e.t() >= tw && "After GC".equals(e.when()) && !Double.isNaN(e.heapUsedMiB())) {
                after.add(e);
            }
        }
        List<Bundle.GcEvent> major = new ArrayList<>();
        List<Bundle.GcEvent> oldGen = new ArrayList<>();
        List<Bundle.GcEvent> young = new ArrayList<>();
        for (Bundle.GcEvent e : after) {
            if (isMajor(e.name())) {
                major.add(e);
            } else if (isYoung(e.name())) {
                young.add(e);
            }
            if (!Double.isNaN(e.oldUsedMiB())) {
                oldGen.add(e);
            }
        }
        major = dedup(major, r);
        oldGen = dedup(oldGen, r);
        young = dedup(young, r);

        List<Bundle.GcEvent> chosen = null;
        if (major.size() >= 3) {
            chosen = major;
            r.seriesPriority = 1;
            r.seriesType = "MAJOR_HEAP";
        } else if (oldGen.size() >= 3) {
            chosen = oldGen;
            r.seriesPriority = 2;
            r.seriesType = "OLD_GEN";
        } else if (young.size() >= 3) {
            chosen = young;
            r.seriesPriority = 3;
            r.seriesType = "YOUNG_HEAP";
        }

        if (chosen == null) {
            r.status = "INSUFFICIENT";
            r.labels.add("NO_SERIES_WITH_3_POINTS");
            return r;
        }
        r.selected = chosen;
        r.nGc = chosen.size();

        // H_max^R области R — по типу серии.
        double hMax = Double.NaN;
        for (Bundle.GcEvent e : chosen) {
            double v = r.seriesPriority == 2 ? e.oldMaxMiB() : e.heapMaxMiB();
            if (!Double.isNaN(v) && v > 0) {
                hMax = Double.isNaN(hMax) ? v : Math.max(hMax, v);
            }
        }
        if (Double.isNaN(hMax)) {
            for (Bundle.HeapSample hs : b.heap) {
                if (hs.hasMax()) {
                    hMax = Math.max(hMax, hs.maxMiB());
                }
            }
        }
        r.hMaxR = hMax;

        double[] t;
        double[] y;
        if (r.seriesPriority == 2) {
            t = new double[chosen.size()];
            y = new double[chosen.size()];
            for (int i = 0; i < chosen.size(); i++) {
                t[i] = chosen.get(i).t();
                y[i] = chosen.get(i).oldUsedMiB();
            }
        } else {
            t = new double[chosen.size()];
            y = new double[chosen.size()];
            for (int i = 0; i < chosen.size(); i++) {
                t[i] = chosen.get(i).t();
                y[i] = chosen.get(i).heapUsedMiB();
            }
        }
        Series s = new Series("G1", t, y);
        r.tObs = s.span();
        r.bH = s.slope();
        r.deltaHatH = r.bH * r.tObs;

        // --- нижний якорь ΔH_min (§6.2) ---------------------------------------
        int[] earlyIdx = Stats.earlyThird(y.length);
        boolean earlyEnough = earlyIdx.length >= 3;
        if (earlyEnough) {
            double[] earlyY = Stats.pick(y, earlyIdx);
            double medE = Stats.median(earlyY);
            r.hFreeE = hMax - medE;
            // Защита базиса: положительный наклон ранней трети.
            double bE = Stats.theilSen(Stats.pick(t, earlyIdx), earlyY);
            double dtauE = t[earlyIdx[earlyIdx.length - 1]] - t[earlyIdx[0]];
            if (medE == 0) {
                r.labels.add("BASELINE_UNAVAILABLE");
                r.deltaHMin = p.nu * hMax;
                r.headroomFallback = true;
            } else {
                if (bE * dtauE >= p.epsE * medE) {
                    r.labels.add("EARLY_BASE_UNSTABLE_H");
                }
                r.deltaHMin = p.nu * Math.max(r.hFreeE, p.epsH * hMax);
            }
        } else {
            r.headroomFallback = true;
            r.deltaHMin = p.nu * hMax;
            r.labels.add("HEADROOM_CAPACITY_ANCHOR");
        }

        // --- f1 -----------------------------------------------------------------
        double denom = p.gamma * hMax - r.deltaHMin;
        if (Double.isNaN(r.bH)) {
            r.f1 = Double.NaN;
            r.sG1 = Double.NaN;
        } else if (!(denom > 0)) {
            r.f1 = 0.0;
            r.sG1 = 0.0;
            r.labels.add("DEGENERATE_DENOMINATOR_F1");
        } else {
            r.f1 = Stats.clip01((r.deltaHatH - r.deltaHMin) / denom);
            r.sG1 = r.f1;
        }

        // --- нормировка-кандидат v2 (attempt-2..5): РАЗМОРОЗКА-1 — теперь
        // ВЕРДИКТ ВЕДЁТ S_v2 (UNFREEZE-1.md). e = dHat/denom — ЗНАКОВОЕ
        // свидетельство (пол НЕ вычитается из числителя — он учитывается
        // классификацией Q); S_v2 = f_a(e), a = Params.sNormA (1.5).
        // Старая f1 сохраняется как публикуемое поле (сравнение серий).
        // Знак: положительное — рост, отрицательное — спад; спад НЕ
        // занижает триггер (в агрегацию уходит положительная проекция,
        // attempt-2 §2.7).
        if (!Double.isNaN(r.deltaHatH) && denom > 0) {
            r.eG1 = r.deltaHatH / denom;
            double a = p.sNormA;
            r.sG1v2 = r.eG1 / Math.sqrt(a * a + r.eG1 * r.eG1);
        }
        if (!Double.isNaN(r.sG1v2)) {
            r.sG1VerdictDriver = r.sG1v2;
        } else if (!Double.isNaN(r.bH)) {
            r.sG1VerdictDriver = Double.isNaN(r.f1) ? 0.0 : r.f1;   // fallback на старую
        }
        // Вход вердикта — S_v2; r.f1 (старая) остаётся только в отчёте.
        r.sG1 = r.sG1VerdictDriver;
        r.verdictScore = r.sG1;
        r.sG1Obs = r.sG1v2;

        // --- статус (§3) --------------------------------------------------------
        if (r.seriesPriority == 1) {
            if (r.nGc >= p.nMinValid && r.tObs >= p.tObsMin) {
                r.status = "VALID";
            } else {
                r.status = "DEGRADED";
                if (r.nGc >= 3 && r.nGc <= 4) {
                    r.labels.add("DEGRADED_FEW_POINTS");
                }
                if (r.tObs < p.tObsMin) {
                    r.shortObs = true;
                    r.labels.add("SHORT_OBS");
                }
            }
        } else {
            r.status = "DEGRADED";
            r.labels.add(r.seriesPriority == 2 ? "OLD_GEN_SERIES" : "YOUNG_SERIES");
            if (r.tObs < p.tObsMin) {
                r.shortObs = true;
                r.labels.add("SHORT_OBS");
            }
        }

        computeDiagnostics(r, b, p, warm);

        return r;
    }

    /**
     * Общие диагностические поля G1 (Q, vDiff, capacityPressure, old-gen,
     * pAvg, LoadMatcher, gcFreed). Не меняет status/score: v9 и v10-A
     * задают их сами до вызова.
     */
    static void computeDiagnostics(Result r, Bundle b, Params p, Warmup.Result warm) {
        computeQ(r, p);
        List<Bundle.GcEvent> chosen = r.selected;
        if (chosen == null || chosen.isEmpty()) {
            return;
        }
        double[] t = new double[chosen.size()];
        double[] y = new double[chosen.size()];
        for (int i = 0; i < chosen.size(); i++) {
            t[i] = chosen.get(i).t();
            y[i] = r.seriesPriority == 2
                    ? chosen.get(i).oldUsedMiB()
                    : chosen.get(i).heapUsedMiB();
        }

        // §6.3 устойчивость тренда
        if (t.length >= 2) {
            double[] v = new double[t.length - 1];
            for (int i = 0; i < v.length; i++) {
                v[i] = (y[i + 1] - y[i]) / (t[i + 1] - t[i]);
            }
            r.vDiff = Stats.mad(v);
        }

        // §6.4 давление ёмкости
        if (!Double.isNaN(r.hMaxR) && r.hMaxR > 0) {
            double hLast = y[y.length - 1];
            r.phiFree = (r.hMaxR - hLast) / r.hMaxR;
            r.capacityPressure = r.phiFree <= p.epsFree
                    && !Double.isNaN(r.bH) && r.bH > 0;
        }

        // §6.5 флаги
        computeOldGenFlag(b, chosen, r);
        r.pAvg = computePauseAvg(b, warm.tw);

        List<LoadMatcher.Window> pool = buildWindows(b, chosen, warm.tw, p.deltaW);
        if (b.load.isEmpty()) {
            for (LoadMatcher.Window w : pool) {
                w.fullLoad = false;
            }
        }
        r.matchedLoad = LoadMatcher.compute(pool, p, r.hMaxR, r.bH, r.tObs);
        r.dMatched = r.matchedLoad.dMatched;
        computeGcFreed(b, chosen, pool, r, p);

        r.ciAutocorrSuspect = r.labels.contains("CI_AUTOCORR_SUSPECT");
        computeRefScores(r, p);
    }

    /**
     * Диагностические v10-A score-поля: S_ref, S_ref_lo/hi. В v9 публикуются,
     * но вердикт не ведут; в v10-A используются как verdictScore (см. G1V10A).
     */
    static void computeRefScores(Result r, Params p) {
        double denom = p.gamma * r.hMaxR - r.deltaHMin;
        if (Double.isNaN(r.bH) || !(denom > 0)) {
            return;
        }
        r.deltaHatRef = r.bH * p.tDurFix;
        r.eG1Ref = r.deltaHatRef / denom;
        double a = p.sNormA;
        r.sG1Ref = r.eG1Ref / Math.sqrt(a * a + r.eG1Ref * r.eG1Ref);
        if (!Double.isNaN(r.qBL) && !Double.isNaN(r.qBU)) {
            double eLo = r.qBL * p.tDurFix / denom;
            double eHi = r.qBU * p.tDurFix / denom;
            r.sRefLo = eLo / Math.sqrt(a * a + eLo * eLo);
            r.sRefHi = eHi / Math.sqrt(a * a + eHi * eHi);
        }
    }

    /**
     * Q (ЭКСПЕРИМЕНТ): достоверность оценки тренда — «насколько надёжно мы
     * вообще смогли установить этот тренд по имеющимся наблюдениям»
     * (оператор, попытки 3–5). Только публикация.
     *
     * <p>Q_ci: ранговый ДИ Сена $C_\alpha\sqrt{n(n-1)(2n+5)/18}$ с инфляцией
     * $\sqrt{(1+\hat\varphi_1^+)/(1-\hat\varphi_1^+)}$ (клэмп $1-\hat\varphi\ge0.05$);
     * вырождение ($C\ge N-2$) или $n<6$ — {@code INSUFFICIENT_FOR_INFERENCE}
     * (attempt-4 §1.1: вырожденный интервал не несёт информации), публикуется
     * как дескриптивный диапазон. Классификация против $\pm\Delta H_{\min}$
     * (attempt-5 §B.1): GROWTH_CONFIRMED / DECLINE_CONFIRMED /
     * FLAT_WITHIN_NOISE / GROWTH_RULED_OUT / DIRECTION_UNRESOLVED.</p>
     */
    private static void computeQ(Result r, Params p) {
        List<Bundle.GcEvent> s = r.selected;
        if (s == null || s.size() < 3 || Double.isNaN(r.deltaHMin)) {
            r.qState = "INSUFFICIENT_FOR_INFERENCE";
            return;
        }
        int n = s.size();
        double[] t = new double[n];
        double[] y = new double[n];
        for (int i = 0; i < n; i++) {
            t[i] = s.get(i).t();
            y[i] = s.get(i).heapUsedMiB();
        }
        // Q_n: разрывы.
        double maxGap = 0;
        for (int i = 1; i < n; i++) {
            maxGap = Math.max(maxGap, t[i] - t[i - 1]);
        }
        r.qMaxGapSec = maxGap;
        // phi1: лаг-1 автокорреляция остатков после съёма тренда Theil-Sen.
        //
        // Q-Fix-1 (03.12.2026): остатки ЦЕНТРИРУЮТСЯ (снимается свободный член).
        // Раньше считалось e = y - bH*t без интерцепта; t — эпоха (~1.8e9 с),
        // поэтому e ≈ const (доминирует -bH*t0), phi1 ≈ 1-1/n при любом n,
        // инфляция ДИ взрывается и ДИ вырожден ВСЕГДА (C ~ 0.9 n^2 >> nn-2 ~
        // 0.5 n^2). На реальных данных v6: e ≈ -553432 МиБ, std 0.001,
        // phi1=0.750=1-1/4, CI_DEGENERATE у 100/100 окон. Автокорреляция
        // определена для ряда остатков с НУЛЕВЫМ средним — центрируем.
        // На тех же данных phi1(центр.) медиана -0.28, inflate ~1.0.
        double[] e = new double[n];
        double meanE = 0;
        for (int i = 0; i < n; i++) {
            e[i] = y[i] - r.bH * t[i];
            meanE += e[i];
        }
        meanE /= n;
        for (int i = 0; i < n; i++) {
            e[i] -= meanE;
        }
        double ss = 0;
        for (double v : e) {
            ss += v * v;
        }
        double phi = ss > 1e-12 ? 0 : 0;
        if (ss > 1e-12) {
            double num = 0;
            for (int i = 0; i + 1 < n; i++) {
                num += e[i] * e[i + 1];
            }
            phi = num / ss;
        }
        r.qPhi1 = phi;
        double phiP = Math.max(phi, 0);
        double inflate = Math.sqrt((1 + phiP) / Math.max(1 - phiP, 0.05));
        r.qInflate = inflate;
        if (n >= 6 && Math.abs(phi) > 0.3 && !r.labels.contains("CI_AUTOCORR_SUSPECT")) {
            r.labels.add("CI_AUTOCORR_SUSPECT");
        }
        // Ранговый ДИ Сена по всем парам.
        int nn = n * (n - 1) / 2;
        double[] slopes = new double[nn];
        int c = 0;
        for (int i = 0; i < n; i++) {
            for (int j = i + 1; j < n; j++) {
                slopes[c++] = (y[j] - y[i]) / (t[j] - t[i]);
            }
        }
        java.util.Arrays.sort(slopes);
        double z = 1.959963984540054;
        double C = z * Math.sqrt(n * (n - 1.0) * (2 * n + 5.0) / 18.0) * inflate;
        double tObs = r.tObs;
        boolean degenerate = C >= nn - 2;
        if (degenerate) {
            r.qBL = slopes[0];
            r.qBU = slopes[nn - 1];
            r.qState = "INSUFFICIENT_FOR_INFERENCE";
            if (!r.labels.contains("CI_DEGENERATE")) {
                r.labels.add("CI_DEGENERATE");
            }
            return;
        }
        int m1 = Math.max(1, (int) Math.round((nn - C) / 2));
        int m2 = Math.min(nn, (int) Math.round((nn + C) / 2) + 1);
        r.qBL = slopes[m1 - 1];
        r.qBU = slopes[m2 - 1];
        if (n < 6) {
            r.qState = "INSUFFICIENT_FOR_INFERENCE";
            return;
        }
        double lo = r.qBL * tObs;
        double hi = r.qBU * tObs;
        double floor = r.deltaHMin;
        if (lo > floor) {
            r.qState = "GROWTH_CONFIRMED";
        } else if (hi < -floor) {
            r.qState = "DECLINE_CONFIRMED";
        } else if (lo >= -floor && hi <= floor) {
            r.qState = "FLAT_WITHIN_NOISE";
        } else if (hi <= floor) {
            r.qState = "GROWTH_RULED_OUT";
        } else {
            r.qState = "DIRECTION_UNRESOLVED";
        }
    }

    private static void computeOldGenFlag(Bundle b, List<Bundle.GcEvent> chosen, Result r) {        List<Bundle.GcEvent> oldSeries = new ArrayList<>();
        for (Bundle.GcEvent e : chosen) {
            if (!Double.isNaN(e.oldUsedMiB())) {
                oldSeries.add(e);
            }
        }
        if (oldSeries.size() >= 3) {
            double[] t = new double[oldSeries.size()];
            double[] y = new double[oldSeries.size()];
            for (int i = 0; i < oldSeries.size(); i++) {
                t[i] = oldSeries.get(i).t();
                y[i] = oldSeries.get(i).oldUsedMiB();
            }
            r.bOld = Stats.theilSen(t, y);
            r.oldGenGrowing = r.bOld > 0;
            if (!Double.isNaN(r.bH) && r.bH > 0) {
                r.sigmaOld = r.bOld / r.bH;
            }
        }
    }

    private static double computePauseAvg(Bundle b, double tw) {
        if (b.pauses.isEmpty() || Double.isNaN(b.tEnd) || b.tEnd <= tw) {
            return Double.NaN;
        }
        double sum = 0;
        for (Bundle.PauseEvent e : b.pauses) {
            if (e.t() >= tw) {
                sum += e.durSec();
            }
        }
        return sum / (b.tEnd - tw);
    }

    /** Окна длины Δ_w с ≥1 сборкой выбранного типа; отклик — последняя сборка. */
    static List<LoadMatcher.Window> buildWindows(Bundle b, List<Bundle.GcEvent> chosen,
                                                 double tw, double deltaW) {
        Map<Integer, LoadMatcher.Window> byWin = new LinkedHashMap<>();
        Map<Integer, Integer> gcCountByWin = new LinkedHashMap<>();
        int idx = 0;
        for (Bundle.GcEvent e : chosen) {
            int wi = (int) Math.floor((e.t() - tw) / deltaW);
            LoadMatcher.Window w = byWin.get(wi);
            if (w == null) {
                w = new LoadMatcher.Window();
                w.idx = idx++;
                byWin.put(wi, w);
                gcCountByWin.put(wi, 0);
            }
            w.t = e.t();
            w.H = e.heapUsedMiB();
            gcCountByWin.put(wi, gcCountByWin.get(wi) + 1);
        }
        // Признаки нагрузки окна (если есть точки нагрузки внутри окна).
        for (Bundle.LoadSample ls : b.load) {
            int wi = (int) Math.floor((ls.t() - tw) / deltaW);
            LoadMatcher.Window w = byWin.get(wi);
            if (w != null) {
                w.rps = ls.rps();
                w.conc = ls.conc();
                w.queue = ls.queue();
                w.fullLoad = true;
            }
        }
        // Прокси аллокаций: медиана темпа [MiB/s] по окну (§6.5).
        Map<Integer, List<Double>> allocByWin = new LinkedHashMap<>();
        for (Bundle.AllocSample as : b.allocRate) {
            int wi = (int) Math.floor((as.t() - tw) / deltaW);
            if (byWin.containsKey(wi)) {
                allocByWin.computeIfAbsent(wi, k -> new ArrayList<>()).add(as.mibps());
            }
        }
        for (Map.Entry<Integer, List<Double>> en : allocByWin.entrySet()) {
            LoadMatcher.Window w = byWin.get(en.getKey());
            double[] a = new double[en.getValue().size()];
            for (int i = 0; i < a.length; i++) {
                a[i] = en.getValue().get(i);
            }
            w.alloc = Stats.median(a);
        }
        // GC-эффективность r_freed(w) — только для окон с ≥ 2 точками GC (§6.5).
        Map<Long, Double> beforeByGc = new LinkedHashMap<>();
        for (Bundle.GcEvent e : b.gc) {
            if ("Before GC".equals(e.when()) && !Double.isNaN(e.heapUsedMiB())) {
                beforeByGc.put(e.gcId(), e.heapUsedMiB());
            }
        }
        Map<Integer, List<double[]>> freedByWin = new LinkedHashMap<>();
        for (Bundle.GcEvent e : chosen) {
            Double before = beforeByGc.get(e.gcId());
            if (before != null) {
                int wi = (int) Math.floor((e.t() - tw) / deltaW);
                freedByWin.computeIfAbsent(wi, k -> new ArrayList<>())
                        .add(new double[]{before - e.heapUsedMiB(), e.heapUsedMiB()});
            }
        }
        for (Map.Entry<Integer, List<double[]>> en : freedByWin.entrySet()) {
            Integer cnt = gcCountByWin.get(en.getKey());
            if (cnt == null || cnt < 2) {
                continue;
            }
            LoadMatcher.Window w = byWin.get(en.getKey());
            double freedSum = 0;
            double[] hArr = new double[en.getValue().size()];
            for (int i = 0; i < hArr.length; i++) {
                freedSum += en.getValue().get(i)[0];
                hArr[i] = en.getValue().get(i)[1];
            }
            double medH = Math.max(Stats.median(hArr), 1e-9);
            w.rFreed = freedSum / (deltaW * medH);
        }
        return new ArrayList<>(byWin.values());
    }

    private static void computeGcFreed(Bundle b, List<Bundle.GcEvent> chosen,
                                       List<LoadMatcher.Window> pool, Result r, Params p) {
        boolean hasAlloc = !b.allocRate.isEmpty();
        boolean hasLoad = !b.load.isEmpty();
        if (!hasAlloc) {
            r.gcFreedFlag = "GC_FLAG_NOT_EVALUATED_ALLOC";
            return;
        }
        if (!hasLoad) {
            r.gcFreedFlag = "GC_FLAG_UNCONDITIONAL";
            // безусловное сравнение третей
            List<LoadMatcher.Window> withRFreed = new ArrayList<>();
            for (LoadMatcher.Window w : pool) {
                if (!Double.isNaN(w.rFreed) && w.rFreed > 0) {
                    withRFreed.add(w);
                }
            }
            if (withRFreed.size() < 3) {
                r.gcFreedFlag = "GC_FLAG_NOT_EVALUATED";
                return;
            }
            int n = withRFreed.size();
            double[] e = new double[0];
            double[] l = new double[0];
            List<Double> el = new ArrayList<>();
            List<Double> ll = new ArrayList<>();
            for (int i = 0; i < Math.max(1, (int) Math.ceil(n / 3.0)); i++) {
                el.add(withRFreed.get(i).rFreed);
            }
            for (int i = (int) Math.floor(2.0 * n / 3.0); i < n; i++) {
                ll.add(withRFreed.get(i).rFreed);
            }
            double me = median(el);
            double ml = median(ll);
            if (me > 0) {
                r.gcFreedRatio = ml / me;
                if (r.gcFreedRatio <= p.thetaRfreed) {
                    r.labels.add("GC_FREES_LITTLE");
                }
            }
            return;
        }
        // matched-pair с охраной по аллокациям
        if (r.matchedLoad == null || r.matchedLoad.pairs.isEmpty()) {
            r.gcFreedFlag = "GC_FLAG_NOT_EVALUATED";
            return;
        }
        List<Double> ratios = new ArrayList<>();
        for (int[] pr : r.matchedLoad.pairs) {
            LoadMatcher.Window e = pool.get(pr[0]);
            LoadMatcher.Window l = pool.get(pr[1]);
            if (Double.isNaN(e.rFreed) || Double.isNaN(l.rFreed) || e.rFreed <= 0) {
                continue;
            }
            if (Double.isNaN(e.alloc) || Double.isNaN(l.alloc)
                    || e.alloc < p.nAllocMin || l.alloc < p.nAllocMin) {
                continue;
            }
            double ratio = l.alloc / e.alloc;
            if (ratio < 1.0 / p.kappaA || ratio > p.kappaA) {
                continue;
            }
            ratios.add(l.rFreed / e.rFreed);
        }
        r.gcPairs = ratios.size();
        if (ratios.size() < 3) {
            r.gcFreedFlag = "GC_FLAG_NOT_EVALUATED";
            return;
        }
        r.gcFreedRatio = median(ratios);
        if (r.gcFreedRatio <= p.thetaRfreed) {
            r.labels.add("GC_FREES_LITTLE");
        }
    }

    private static double median(List<Double> l) {
        double[] a = new double[l.size()];
        for (int i = 0; i < a.length; i++) {
            a[i] = l.get(i);
        }
        return Stats.median(a);
    }
}
