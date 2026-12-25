package lab.detector;

import java.util.ArrayList;
import java.util.List;
import java.util.Map;

import lab.common.Json;

/**
 * Разобранный пакет телеметрии (вход детектора). Формат — единый для всех
 * приложений и не зависит от конкретного сценария: см. docs/TELEMETRY.md.
 *
 * <p>Единицы: время — секунды (эпоха JFR / epoch), память — MiB, кроме полей,
 * где явно указано иное. Все ряды приходят из модуля сбора телеметрии
 * ({@code lab.telemetry}), а не из приложения напрямую.</p>
 */
public final class Bundle {

    public Map<String, Object> raw;

    // Идентификация запуска
    public String runId;
    public String appId;
    public String scenarioId;
    public String scenarioType;
    public String scenarioClass;
    public List<String> leakTypes = new ArrayList<>();
    public List<String> expectedMemoryDomain = new ArrayList<>();
    public String expectedGrowthPattern;
    public long seed;

    // Запись
    public double tStart;
    public double tEnd;
    public double tDur;
    public double jvmStart;
    public boolean hasJvmStart;

    // Ряды
    public List<GcEvent> gc = new ArrayList<>();
    public List<PauseEvent> pauses = new ArrayList<>();
    public List<MetaSample> metaspace = new ArrayList<>();
    public List<ClassEvent> classLoad = new ArrayList<>();
    public List<ClassEvent> classUnload = new ArrayList<>();
    public List<OldSample> oldSamples = new ArrayList<>();
    /**
     * Снимок путей удержания (f24, §7): выборки из дампа
     * {@code path-to-gc-roots=true} с реальными цепочками и GC-корнем.
     * Пусто — если снимок не снят (тогда f24 невычислима).
     */
    public List<RetentionSample> retention = new ArrayList<>();
    public List<CountSlice> objectCount = new ArrayList<>();
    public List<ContSample> container = new ArrayList<>();
    public List<HeapSample> heap = new ArrayList<>();
    public List<LoadSample> load = new ArrayList<>();
    /** Прокси темпа аллокаций (§6.5): real-телеметрия, не оценка. */
    public List<AllocSample> allocRate = new ArrayList<>();
    public Sampling sampling = new Sampling();
    public List<String> collectionWarnings = new ArrayList<>();

    /** Ошибки сбора по каналам — не подменяются нулями, а публикуются как есть. */
    public List<String> collectionErrors = new ArrayList<>();

    public record GcEvent(double t, long gcId, String when, double heapUsedMiB,
                          double heapCommittedMiB, double heapMaxMiB, String name,
                          String space, double oldUsedMiB, double oldMaxMiB) {
    }

    public record PauseEvent(double t, long gcId, String name, double durSec) {
    }

    public record MetaSample(double t, double usedMiB, double committedMiB,
                             double reservedMiB, boolean hasMax, double maxMiB) {
    }

    public record ClassEvent(double t, long classCount, long classes) {
    }

    public record OldSample(double t, String cls, double allocationTime,
                            double ageSec, double sizeBytes) {
    }

    /** Выборка снимка удержаний: класс, цепочка (класс + держатели) и GC-корень. */
    public record RetentionSample(String cls, List<String> chain, String root) {
    }

    public record CountEntry(String cls, long count, double totalSizeMiB) {
    }

    public record CountSlice(double t, List<CountEntry> entries) {
    }

    public record ContSample(double t, double memCurMiB, boolean hasLimit,
                             double memLimitMiB, double anonMiB, double fileMiB,
                             double rssMiB) {
    }

    public record HeapSample(double t, double usedMiB, double committedMiB,
                             boolean hasMax, double maxMiB, double nonHeapUsedMiB,
                             double metaUsedMiB, double metaCommittedMiB,
                             long threadCount) {
    }

    public record LoadSample(double t, double rps, double conc, double queue) {
    }

    /** Точка темпа аллокаций [MiB/s] — прокси A_w для §6.5. */
    public record AllocSample(double t, double mibps) {
    }

    public static final class Sampling {
        public boolean enabled;
        public double intervalMs = Double.NaN;
        public double cutoffMiB = Double.NaN;
        public boolean configChanged;
    }

    public static Bundle fromJson(Map<String, Object> root) {
        Bundle b = new Bundle();
        b.raw = root;
        b.runId = Json.str(root, "runId", null);
        b.appId = Json.str(root, "appId", null);
        b.scenarioId = Json.str(root, "scenarioId", null);
        b.scenarioType = Json.str(root, "scenarioType", null);
        b.scenarioClass = Json.str(root, "scenarioClass", null);
        b.expectedGrowthPattern = Json.str(root, "expectedGrowthPattern", null);
        b.seed = lng(root, "seed", 0L);
        b.leakTypes = strList(root, "leakTypes");
        b.expectedMemoryDomain = strList(root, "expectedMemoryDomain");

        b.tStart = dbl(root, "recording.startSec", Double.NaN);
        b.tEnd = dbl(root, "recording.endSec", Double.NaN);
        b.tDur = dbl(root, "recording.durationSec",
                Double.isNaN(b.tStart) || Double.isNaN(b.tEnd) ? Double.NaN : b.tEnd - b.tStart);
        Double js = Json.dbl(root, "recording.jvmStartSec", null);
        if (js != null && !js.isNaN()) {
            b.jvmStart = js;
            b.hasJvmStart = true;
        }

        for (Object o : list(root, "gc")) {
            Map<String, Object> m = Json.asMap(o);
            b.gc.add(new GcEvent(
                    dbl(m, "t", Double.NaN),
                    (long) dbl(m, "gcId", -1),
                    Json.str(m, "when", null),
                    dbl(m, "heapUsedMiB", Double.NaN),
                    dbl(m, "heapCommittedMiB", Double.NaN),
                    dbl(m, "heapMaxMiB", Double.NaN),
                    Json.str(m, "name", ""),
                    Json.str(m, "space", null),
                    dbl(m, "oldUsedMiB", Double.NaN),
                    dbl(m, "oldMaxMiB", Double.NaN)));
        }
        for (Object o : list(root, "pauses")) {
            Map<String, Object> m = Json.asMap(o);
            b.pauses.add(new PauseEvent(
                    dbl(m, "t", Double.NaN), (long) dbl(m, "gcId", -1),
                    Json.str(m, "name", ""), dbl(m, "durationSec", 0)));
        }
        for (Object o : list(root, "metaspace")) {
            Map<String, Object> m = Json.asMap(o);
            Double mx = Json.dbl(m, "maxMiB", null);
            b.metaspace.add(new MetaSample(
                    dbl(m, "t", Double.NaN), dbl(m, "usedMiB", Double.NaN),
                    dbl(m, "committedMiB", Double.NaN), dbl(m, "reservedMiB", Double.NaN),
                    mx != null && !mx.isNaN() && mx > 0, mx == null ? Double.NaN : mx));
        }
        for (Object o : list(root, "classLoad")) {
            Map<String, Object> m = Json.asMap(o);
            b.classLoad.add(new ClassEvent(dbl(m, "t", Double.NaN),
                    (long) dbl(m, "classCount", -1), (long) dbl(m, "classesLoaded", 1)));
        }
        for (Object o : list(root, "classUnload")) {
            Map<String, Object> m = Json.asMap(o);
            b.classUnload.add(new ClassEvent(dbl(m, "t", Double.NaN),
                    (long) dbl(m, "classCount", -1), (long) dbl(m, "classesUnloaded", 1)));
        }
        for (Object o : list(root, "oldSamples")) {
            Map<String, Object> m = Json.asMap(o);
            b.oldSamples.add(new OldSample(
                    dbl(m, "t", Double.NaN), Json.str(m, "objectClass", "unknown"),
                    dbl(m, "allocationTime", Double.NaN), dbl(m, "objectAgeSec", Double.NaN),
                    dbl(m, "lastKnownHeapUsageBytes", 0)));
        }
        for (Object o : list(root, "retention")) {
            Map<String, Object> m = Json.asMap(o);
            List<String> chain = new ArrayList<>();
            for (Object e : list(m, "referrerChain")) {
                chain.add(String.valueOf(e));
            }
            b.retention.add(new RetentionSample(
                    Json.str(m, "objectClass", "unknown"), chain,
                    Json.str(m, "retentionRoot", "")));
        }
        for (Object o : list(root, "objectCount")) {
            Map<String, Object> m = Json.asMap(o);
            List<CountEntry> es = new ArrayList<>();
            for (Object e : list(m, "entries")) {
                Map<String, Object> em = Json.asMap(e);
                es.add(new CountEntry(Json.str(em, "objectClass", "unknown"),
                        (long) dbl(em, "count", 0), dbl(em, "totalSizeMiB", 0)));
            }
            b.objectCount.add(new CountSlice(dbl(m, "t", Double.NaN), es));
        }
        for (Object o : list(root, "container")) {
            Map<String, Object> m = Json.asMap(o);
            Double lim = Json.dbl(m, "memLimitMiB", null);
            b.container.add(new ContSample(
                    dbl(m, "t", Double.NaN), dbl(m, "memCurMiB", Double.NaN),
                    lim != null && !lim.isNaN() && lim > 0, lim == null ? Double.NaN : lim,
                    dbl(m, "anonMiB", Double.NaN), dbl(m, "fileMiB", Double.NaN),
                    dbl(m, "rssMiB", Double.NaN)));
        }
        for (Object o : list(root, "heap")) {
            Map<String, Object> m = Json.asMap(o);
            Double mx = Json.dbl(m, "heapMaxMiB", null);
            b.heap.add(new HeapSample(
                    dbl(m, "t", Double.NaN), dbl(m, "heapUsedMiB", Double.NaN),
                    dbl(m, "heapCommittedMiB", Double.NaN),
                    mx != null && !mx.isNaN() && mx > 0, mx == null ? Double.NaN : mx,
                    dbl(m, "nonHeapUsedMiB", Double.NaN), dbl(m, "metaUsedMiB", Double.NaN),
                    dbl(m, "metaCommittedMiB", Double.NaN),
                    (long) dbl(m, "threadCount", -1)));
        }
        for (Object o : list(root, "load")) {
            Map<String, Object> m = Json.asMap(o);
            b.load.add(new LoadSample(dbl(m, "t", Double.NaN), dbl(m, "rps", 0),
                    dbl(m, "conc", 0), dbl(m, "queue", 0)));
        }
        for (Object o : list(root, "allocRate")) {
            Map<String, Object> m = Json.asMap(o);
            b.allocRate.add(new AllocSample(dbl(m, "t", Double.NaN), dbl(m, "mibps", 0)));
        }
        Map<String, Object> sm = Json.asMap(Json.get(root, "sampling"));
        if (sm != null) {
            b.sampling.enabled = Boolean.TRUE.equals(Json.bool(sm, "enabled", Boolean.FALSE));
            Double iv = Json.dbl(sm, "intervalMs", null);
            b.sampling.intervalMs = iv == null ? Double.NaN : iv;
            Double cu = Json.dbl(sm, "cutoffMiB", null);
            b.sampling.cutoffMiB = cu == null ? Double.NaN : cu;
            b.sampling.configChanged = Boolean.TRUE.equals(Json.bool(sm, "configChanged", Boolean.FALSE));
        }
        b.collectionWarnings = strList(root, "collectionWarnings");
        b.collectionErrors = strList(root, "collectionErrors");
        return b;
    }

    private static List<Object> list(Object root, String path) {
        List<Object> l = Json.asList(Json.get(root, path));
        return l == null ? new ArrayList<>() : l;
    }

    private static List<String> strList(Object root, String path) {
        List<String> out = new ArrayList<>();
        List<Object> l = Json.asList(Json.get(root, path));
        if (l != null) {
            for (Object o : l) {
                if (o != null) {
                    out.add(o.toString());
                }
            }
        }
        return out;
    }

    private static double dbl(Object root, String path, double d) {
        Double v = Json.dbl(root, path, null);
        return v == null ? d : v;
    }

    private static long lng(Object root, String path, long d) {
        Long v = Json.lng(root, path, null);
        return v == null ? d : v;
    }

    /** Упорядоченный ряд значений heapUsed из GC-событий, отобранных фильтром. */
    public Series seriesOf(List<GcEvent> events) {
        double[] t = new double[events.size()];
        double[] y = new double[events.size()];
        for (int i = 0; i < events.size(); i++) {
            t[i] = events.get(i).t();
            y[i] = events.get(i).heapUsedMiB();
        }
        return new Series("heapUsed", t, y);
    }
}
