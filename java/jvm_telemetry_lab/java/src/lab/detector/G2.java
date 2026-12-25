package lab.detector;

import java.util.ArrayList;
import java.util.Comparator;
import java.util.LinkedHashMap;
import java.util.LinkedHashSet;
import java.util.List;
import java.util.Locale;
import java.util.Map;
import java.util.Set;
import java.util.regex.Pattern;

import lab.common.Json;
import lab.common.Stats;

/**
 * Канал G2 — пер-классовая динамика долгоживущих объектов (Final2.md §7).
 * Окна длины Δ_w, доли наблюдений m_c(w), нормированная динамика g_c, кандидаты,
 * основной индикатор x21/f21 = S_g2, флаги §7.4.
 */
public final class G2 {

    /** Индекс слота массива в метке перехода: {@code [i]} или {@code [i/size]}. */
    private static final Pattern ARRAY_INDEX = Pattern.compile("\\[\\d+(?:/\\d+)?\\]");

    public static final class ClassStat {
        public String cls;
        public double qc;
        public double gc;
        public double sc;
        public double scAbs = Double.NaN;
        public double ec;
        public int rc;
        public double nLate;
        public boolean lateFlat;
        public boolean shareOnlyGrowth;
        public List<Double> shares = new ArrayList<>();
        public List<Double> counts = new ArrayList<>();

        Map<String, Object> toJson() {
            Map<String, Object> m = Json.obj();
            m.put("class", cls);
            m.put("q_c", qc);
            m.put("g_c", gc);
            m.put("s_c", sc);
            m.put("s_c_abs", scAbs);
            m.put("e_c", ec);
            m.put("R_c", rc);
            m.put("n_late", nLate);
            m.put("LATE_FLAT", lateFlat);
            m.put("SHARE_ONLY_GROWTH", shareOnlyGrowth);
            return m;
        }
    }

    public static final class Result {
        public String status = "UNAVAILABLE";
        public int wValid;
        public int wTotal;
        public double deltaW;
        public double x21 = 0;
        public double f21 = Double.NaN;
        public double sG2 = Double.NaN;
        public double concF22 = Double.NaN;
        public double f24 = Double.NaN;
        public double x23 = Double.NaN;
        public boolean absTrendUnreliable;
        public double freshnessF25 = Double.NaN;
        public boolean samplingConfigChanged;
        public double tObs = Double.NaN;
        public double nFloor = Double.NaN;
        public double nTilde = Double.NaN;
        public double deltaTauEL = Double.NaN;
        public final List<ClassStat> candidates = new ArrayList<>();
        public final List<ClassStat> allClasses = new ArrayList<>();
        public final List<String> labels = new ArrayList<>();
        public final List<String> notes = new ArrayList<>();

        public Map<String, Object> toJson() {
            Map<String, Object> m = Json.obj();
            m.put("status", status);
            m.put("W_valid", wValid);
            m.put("W_total", wTotal);
            m.put("deltaW", deltaW);
            m.put("x21", x21);
            m.put("f21", f21);
            m.put("S_g2", sG2);
            m.put("f22_concentration", concF22);
            m.put("f24_retention_repeatability", f24);
            m.put("x23_sampleVolumeTrend", x23);
            m.put("ABS_TREND_UNRELIABLE", absTrendUnreliable);
            m.put("f25_freshness", freshnessF25);
            m.put("SAMPLING_CONFIG_CHANGED", samplingConfigChanged);
            m.put("tObs", tObs);
            m.put("nFloor", nFloor);
            m.put("nTilde", nTilde);
            m.put("deltaTauEL", deltaTauEL);
            List<Object> cand = Json.arr();
            for (ClassStat c : candidates) {
                cand.add(c.toJson());
            }
            m.put("candidates", cand);
            m.put("labels", new ArrayList<Object>(labels));
            m.put("notes", new ArrayList<Object>(notes));
            return m;
        }
    }

    public static Result compute(Bundle b, Params p, Warmup.Result warm) {
        Result r = new Result();
        r.deltaW = p.deltaW;
        if (!b.sampling.enabled && b.oldSamples.isEmpty()) {
            r.status = "UNAVAILABLE";
            r.labels.add("G2_DISABLED");
            return r;
        }
        r.samplingConfigChanged = b.sampling.configChanged;
        if (r.samplingConfigChanged) {
            r.labels.add("SAMPLING_CONFIG_CHANGED");
        }
        double tw = warm.tw;
        double tend = b.tEnd;
        int wTotal = (int) Math.floor((tend - tw) / p.deltaW);
        r.wTotal = wTotal;
        if (wTotal < 1) {
            r.status = "INSUFFICIENT";
            return r;
        }

        // Разложение наблюдений по окнам и классам.
        // G2-Fix-1 (рецензия 02.12.2026): объекты внутренней телеметрии стенда
        // (lab.appkit.*) — самоизмерение, не утечка приложения: их тренд
        // отражает поведение измерительного инструмента (кольцевой буфер
        // Sample), а не бизнеса. Такой класс НЕ должен становиться кандидатом.
        //
        // УЗКИЙ ФИКС (ревизия 03.12.2026, после регресса v6): инструмент
        // исключается ТОЛЬКО из списка кандидатов, но ОСТАЁТСЯ в знаменателе
        // долей n(w). Первая реализация выбрасывала его и из знаменателя — при
        // высокой доле инструмента база сжималась, доли прикладных классов
        // раздувались и их тренд ложно «проявлялся» (доказано: BENIGN_025,
        // S_g2 0.185→0.877). Знаменатель сохраняется как до фикса, счёт
        // исключённых публикуется (молча не выбрасывается).
        long[] nW = new long[wTotal];
        Map<String, long[]> nCW = new LinkedHashMap<>();
        long[] lastAllocTs = new long[0];
        Map<String, Double> lastAlloc = new LinkedHashMap<>();
        long selfExcluded = 0;
        for (Bundle.OldSample s : b.oldSamples) {
            if (s.t() < tw) {
                continue;
            }
            int wi = (int) Math.floor((s.t() - tw) / p.deltaW);
            if (wi < 0 || wi >= wTotal) {
                wi = Math.min(wTotal - 1, Math.max(0, wi));
            }
            // Знаменатель долей n(w): учитываем ВСЕ наблюдения, включая
            // инструмент (как до фикса) — иначе меняется нормировка долей.
            nW[wi]++;
            if (isInternalInstrumentation(s.cls())) {
                selfExcluded++;   // кандидатом не становится, но в n(w) учтён
                continue;
            }
            long[] arr = nCW.computeIfAbsent(s.cls(), k -> new long[wTotal]);
            arr[wi]++;
            if (!Double.isNaN(s.allocationTime())) {
                lastAlloc.merge(s.cls(), s.allocationTime(), Math::max);
            }
        }

        // Валидные окна (n(w) > 0), хронологический порядок.
        List<Integer> valid = new ArrayList<>();
        for (int i = 0; i < wTotal; i++) {
            if (nW[i] > 0) {
                valid.add(i);
            }
        }
        r.wValid = valid.size();
        if (r.wValid < 3) {
            r.status = "INSUFFICIENT";
            r.labels.add("G2_FEW_VALID_WINDOWS");
            return r;
        }
        r.status = r.wValid >= p.minW ? "VALID" : "DEGRADED";

        int wv = r.wValid;
        int eCount = (int) Math.ceil(wv / 3.0);
        int lFrom = (int) Math.floor(2.0 * wv / 3.0);   // 0-based начало поздней трети
        List<Integer> earlyWin = valid.subList(0, eCount);
        List<Integer> lateWin = valid.subList(lFrom, wv);

        double[] tau = new double[wv];
        for (int i = 0; i < wv; i++) {
            int wi = valid.get(i);
            double t0 = tw + wi * p.deltaW;
            tau[i] = t0 + p.deltaW / 2.0;
        }
        r.tObs = tau[wv - 1] - tau[0];
        double medTauE = median(tau, 0, eCount);
        double medTauL = median(tau, lFrom, wv);
        r.deltaTauEL = medTauL - medTauE;

        double[] nValid = new double[wv];
        for (int i = 0; i < wv; i++) {
            nValid[i] = nW[valid.get(i)];
        }
        r.nTilde = Stats.median(nValid);
        r.nFloor = Math.max(3.0, p.thetaN * r.nTilde);

        // Тренд объёма выборки x23 и разброс (§7.4).
        r.x23 = wv >= 3 ? Stats.theilSen(tau, nValid) : Double.NaN;
        double madN = Stats.mad(nValid);
        boolean drift = !Double.isNaN(r.x23) && Math.abs(r.x23) * r.tObs >= p.thetaVol * r.nTilde;
        boolean spread = madN >= p.thetaVol * r.nTilde;
        r.absTrendUnreliable = drift || spread;
        if (r.absTrendUnreliable) {
            r.labels.add("ABS_TREND_UNRELIABLE");
        }

        // Пер-классовые характеристики.
        double sumE = 0;
        List<ClassStat> all = new ArrayList<>();
        for (Map.Entry<String, long[]> en : nCW.entrySet()) {
            String cls = en.getKey();
            long[] arr = en.getValue();
            ClassStat cs = new ClassStat();
            cs.cls = cls;

            double[] share = new double[wv];
            double[] cnt = new double[wv];
            for (int i = 0; i < wv; i++) {
                int wi = valid.get(i);
                cnt[i] = arr[wi];
                share[i] = arr[wi] / (double) nW[wi];
                cs.shares.add(share[i]);
                cs.counts.add(cnt[i]);
            }
            double[] shareE = sub(share, 0, eCount);
            double[] shareL = sub(share, lFrom, wv);
            double[] cntL = sub(cnt, lFrom, wv);
            double mE = Stats.median(shareE);
            double mL = Stats.median(shareL);
            cs.qc = mL;
            cs.nLate = Stats.median(cntL);
            cs.sc = wv >= 3 ? Stats.theilSen(tau, share) : Double.NaN;
            cs.scAbs = wv >= 3 ? Stats.theilSen(tau, cnt) : Double.NaN;
            double denom = Math.max(cs.qc, p.qFloor);
            cs.gc = Double.isNaN(cs.sc) ? Double.NaN
                    : Stats.clip01(cs.sc * r.deltaTauEL / denom);
            cs.ec = Double.isNaN(cs.gc) ? Double.NaN : cs.qc * Math.min(1.0, cs.gc);
            int rc = 0;
            for (int i = 0; i < wv; i++) {
                if (arr[valid.get(i)] > 0) {
                    rc++;
                }
            }
            cs.rc = rc;
            cs.shareOnlyGrowth = !Double.isNaN(cs.sc) && cs.sc > 0
                    && !Double.isNaN(cs.scAbs) && cs.scAbs <= 0;
            double madL = Stats.mad(shareL);
            cs.lateFlat = cs.qc > 0 && cs.gc > 0 && madL <= p.thetaFlat * cs.qc;
            if (cs.shareOnlyGrowth) {
                r.labels.add("SHARE_ONLY_GROWTH:" + cls);
            }
            all.add(cs);
        }
        all.sort(Comparator.comparingDouble((ClassStat c) -> Double.isNaN(c.ec) ? -1 : c.ec).reversed());
        r.allClasses.addAll(all);

        // Кандидаты §7.2.
        List<ClassStat> cand = new ArrayList<>();
        for (ClassStat cs : all) {
            if (cs.rc >= p.mW && cs.qc >= p.qFloor && cs.nLate >= r.nFloor
                    && !Double.isNaN(cs.sc) && cs.sc > 0 && !Double.isNaN(cs.ec)) {
                cand.add(cs);
            }
        }
        double e1 = 0;
        double eSum = 0;
        for (ClassStat cs : cand) {
            eSum += cs.ec;
            e1 = Math.max(e1, cs.ec);
        }
        r.x21 = e1;
        r.f21 = Stats.clip01((r.x21 - p.L21) / (p.U21 - p.L21));
        r.sG2 = r.f21;
        r.concF22 = eSum > 0 ? e1 / eSum : Double.NaN;

        // Передача этапу 2 (§7.4): top-N кандидатов по e_c.
        for (int i = 0; i < Math.min(p.nCand, cand.size()); i++) {
            r.candidates.add(cand.get(i));
        }

        // f25 свежесть: доля кандидатов с allocationTime >= T_w (в пределах записи).
        if (!cand.isEmpty()) {
            int fresh = 0;
            int withAlloc = 0;
            for (ClassStat cs : cand) {
                Double a = lastAlloc.get(cs.cls);
                if (a != null) {
                    withAlloc++;
                    if (a >= tw) {
                        fresh++;
                    }
                }
            }
            r.freshnessF25 = withAlloc > 0 ? fresh / (double) withAlloc : Double.NaN;
        }
        // G2-Fix-1: публикация счётчика исключённых самоизмерений.
        if (selfExcluded > 0) {
            r.notes.add("G2-Fix-1: исключено " + selfExcluded
                    + " наблюдений внутренней телеметрии стенда (lab.appkit.*) — "
                    + "самоизмерение, не утечка приложения.");
        }
        computeF24(r, p, cand, b);
        return r;
    }

    /**
     * G2-Fix-1 (рецензия 02.12.2026): внутренние классы инструмента —
     * явный перечень, не «все системные». {@code lab.appkit.*} — фреймворк
     * стенда: телеметрия (TelemetrySampler$Sample и его соседи по пакету)
     * удерживается самим измерителем и её тренд отражает поведение
     * инструмента, не приложения (v5: BENIGN_055/066, FP от кандидата
     * TelemetrySampler$Sample — самоизмерение).
     *
     * <p><b>Узкий фикс (03.12.2026):</b> такие наблюдения исключаются только
     * из списка кандидатов; в знаменателе долей {@code n(w)} они остаются
     * (см. комментарий в {@link #compute}). Так самоизмерение не даёт
     * кандидата, но нормировка долей прикладных классов не меняется.</p>
     */
    static boolean isInternalInstrumentation(String cls) {
        return cls != null && cls.startsWith("lab.appkit.");
    }

    /**
     * f24 — «повторяемость путей удержания» (§7 Final2.md): по снимку
     * {@code path-to-gc-roots=true} для top-N кандидатов считаем долю выборок,
     * чей путь удержания совпадает с модальным путём своего класса (цепочка
     * классов/полей + GC-корень). 1 — все выборки класса держатся одинаково
     * (систематическое удержание), ⟶ 0 — пути разнородны. Нет снимка —
     * не вычисляем (не подменяем нулём), §12/§22.
     */
    private static void computeF24(Result r, Params p, List<ClassStat> cand, Bundle b) {
        if (b.retention.isEmpty()) {
            r.notes.add("f24 не вычислена: снимок path-to-gc-roots не снят "
                    + "(поле root/referrer в JFR отсутствует).");
            return;
        }
        Set<String> top = new LinkedHashSet<>();
        for (int i = 0; i < Math.min(p.nCand, cand.size()); i++) {
            top.add(cand.get(i).cls);
        }
        // G2-Fix-2: выборки без пригодного корня/цепочки не считаются
        // подтверждением пути; счёт отброшенных публикуется.
        long[] unusable = new long[1];
        r.f24 = f24(b.retention, top, unusable);
        if (unusable[0] > 0) {
            r.notes.add("f24: " + unusable[0] + " выборок снимка без пригодного "
                    + "корня/цепочки исключены (путь не установлен, не подтверждён).");
        }
        if (Double.isNaN(r.f24)) {
            r.notes.add("f24 не вычислена: в снимке нет пригодных выборок top-N кандидатов.");
        } else {
            long used = b.retention.stream()
                    .filter(s -> top.isEmpty() || top.contains(s.cls())).count();
            r.notes.add(String.format(Locale.ROOT,
                    "f24=%.3f по %d выборкам снимка", r.f24, used));
        }
    }

    /**
     * f24 по снимку и множеству классов top-N: доля выборок, чья сигнатура
     * пути совпадает с модальной сигнатурой своего класса. {@code NaN} — если
     * выборок нет (не подменяем нулём, §12).
     *
     * <p><b>G2-Fix-2</b> (рецензия 02.12.2026): «повторяемость класса ≠
     * повторяемость пути удержания». Выборки без пригодного GC-корня
     * ({@code retentionRoot} пуст) или с тривиальной цепочкой (длина ≤ 2 —
     * только класс выборки, без держателя) НЕ считаются подтверждением
     * пути: они не участвуют ни в числителе, ни в знаменателе. Если после
     * фильтра пригодных выборок нет — {@code NaN} («пути не установлены»),
     * а не 1 («все пути одинакови»). Счёт отброшенных публикуется.</p>
     */
    static double f24(List<Bundle.RetentionSample> retention, Set<String> topClasses) {
        return f24(retention, topClasses, null);
    }

    static double f24(List<Bundle.RetentionSample> retention, Set<String> topClasses,
                      long[] unusableOut) {
        Map<String, Map<String, Integer>> byClass = new LinkedHashMap<>();
        long unusable = 0;
        for (Bundle.RetentionSample s : retention) {
            if (!topClasses.isEmpty() && !topClasses.contains(s.cls())) {
                continue;
            }
            // G2-Fix-2: без корня или с тривиальной цепочкой «путь» не
            // установлен — не подтверждение и не опровержение.
            boolean hasRoot = s.root() != null && !s.root().isBlank();
            boolean hasChain = s.chain() != null && s.chain().size() >= 2;
            if (!hasRoot || !hasChain) {
                unusable++;
                continue;
            }
            byClass.computeIfAbsent(s.cls(), k -> new LinkedHashMap<>())
                    .merge(signature(s), 1, Integer::sum);
        }
        if (unusableOut != null && unusableOut.length > 0) {
            unusableOut[0] = unusable;
        }
        long total = 0;
        long modal = 0;
        for (Map<String, Integer> m : byClass.values()) {
            int mx = 0;
            int sum = 0;
            for (int v : m.values()) {
                mx = Math.max(mx, v);
                sum += v;
            }
            total += sum;
            modal += mx;
        }
        return total > 0 ? modal / (double) total : Double.NaN;
    }

    /**
     * Сигнатура пути удержания (для f24): структурный путь от выборки к
     * GC-корню. Из цепочки убираются несущественные детали, которые делали бы
     * f24 мерой «номера слота/длины списка», а не повторяемости структуры:
     * индекс элемента массива ({@code [i]}, {@code [i/size]}) → {@code []}, а
     * подряд идущие переходы к одному и тому же классу схлопываются (объект в
     * голове бакета и в его середине дают один путь). Имена полей сохраняются.
     * См. {@code SPEC_AMBIGUITIES.md} #19.
     */
    private static String signature(Bundle.RetentionSample s) {
        List<String> out = new ArrayList<>();
        String prevCls = null;
        for (String e : s.chain()) {
            int k = e.lastIndexOf(" -> ");
            String label = k >= 0 ? e.substring(0, k) : "";
            String cls = k >= 0 ? e.substring(k + 4) : e;
            label = ARRAY_INDEX.matcher(label).replaceAll("[]");
            if (out.isEmpty() || !cls.equals(prevCls)) {
                out.add(label.isEmpty() ? cls : label + " -> " + cls);
                prevCls = cls;
            }
        }
        String root = s.root() == null ? "" : s.root();
        return String.join(" > ", out) + " @@ " + root;
    }

    private static double[] sub(double[] a, int from, int to) {
        double[] r = new double[to - from];
        System.arraycopy(a, from, r, 0, to - from);
        return r;
    }

    private static double median(double[] a, int from, int to) {
        double[] r = sub(a, from, to);
        return Stats.median(r);
    }
}
