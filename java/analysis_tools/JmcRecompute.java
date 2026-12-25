import java.nio.file.Path;
import java.time.Instant;
import java.util.ArrayList;
import java.util.HashMap;
import java.util.List;
import java.util.Map;

import jdk.jfr.consumer.RecordedClass;
import jdk.jfr.consumer.RecordedEvent;
import jdk.jfr.consumer.RecordedObject;
import jdk.jfr.consumer.RecordingFile;

/**
 * Offline, 1:1 recomputation of the score produced by JDK Mission Control's
 * {@code IncreasingLiveSetRule} (JMC "Heap Live Set Trend" / Leak Detector),
 * from a raw JFR file. No JMC installation is used.
 *
 * <p>Every formula below is a direct transcription of the JMC source:
 * <ul>
 *   <li>{@code RulesToolkit.leastSquareMemory(items, END_TIME, HEAP_USED)} — slope in MiB/s over
 *       the {@code jdk.GCHeapSummary} events filtered to {@code when == "After GC"}; time is
 *       {@code clampedLongValueIn(EPOCH_S)} (whole seconds), memory {@code clampedLongValueIn(MEBIBYTES)}
 *       (whole MiB).</li>
 *   <li>{@code getPostWarmupTime} — first timestamp where the class-loading statistic
 *       {@code loadedClassCount} exceeds {@code 0.9 * maxLoadedClass} (CLASSES_LOADED_PERCENT=90%).</li>
 *   <li>{@code postWarmupHeapSize} — first {@code heapUsed} among After-GC summaries with
 *       START_TIME &gt;= postWarmupTime.</li>
 *   <li>{@code score = RulesToolkit.mapExp100(liveSetIncreasePerSecond / postWarmupHeapSize, 0.01)}
 *       (PERCENT_OF_HEAP_INCREASE_PER_SECOND = 0.01), i.e. score 75 at 1%/s.</li>
 *   <li>Gates: if there are no OLD collections and youngCollections &lt;= 4 →
 *       {@code getTooFewEventsResult}; if no old collections → score capped at 74.</li>
 *   <li>{@code JdkFilters.OLD_GARBAGE_COLLECTION = type jdk.OldGarbageCollection},
 *       {@code YOUNG_GARBAGE_COLLECTION = type jdk.YoungGarbageCollection},
 *       {@code CLASS_LOAD_STATISTICS = type jdk.ClassLoadingStatistics},
 *       {@code HEAP_SUMMARY = type jdk.GCHeapSummary}.</li>
 *   <li>{@code calculateGroupingScore} by {@code oldObjectClass} + {@code calculateBalanceScore}
 *       (used when the reference tree has no referrer chains).</li>
 * </ul>
 *
 * Output: one JSON object per file on stdout.
 */
public final class JmcRecompute {

    // JMC constants
    static final double PERCENT_OF_HEAP_INCREASE_PER_SECOND = 0.01;
    static final double CLASSES_LOADED_PERCENT = 0.90;
    static final long YOUNG_COLLECTION_THRESHOLD = 4;

    public static void main(String[] args) throws Exception {
        StringBuilder sb = new StringBuilder();
        sb.append("[");
        boolean first = true;
        for (String a : args) {
            if (!first) {
                sb.append(",");
            }
            first = false;
            sb.append(recompute(Path.of(a)));
        }
        sb.append("]");
        System.out.println(sb);
    }

    static final class AfterGc {
        long timeSec;   // whole epoch seconds (clampedLongValueIn EPOCH_S)
        long memMiB;    // whole MiB (clampedLongValueIn MEBIBYTES)
        double rawMiB;  // un-truncated, for reporting only
    }

    static String recompute(Path file) throws Exception {
        List<AfterGc> afterGc = new ArrayList<>();
        long nClassLoad = 0, nClassUnload = 0, nClassLoadingStats = 0;
        long nYoungGc = 0, nOldGc = 0, nGarbageCollection = 0;
        Map<String, Integer> gcNames = new HashMap<>();
        List<long[]> classLoadEvents = new ArrayList<>(); // [timeSec, cumulativeLoaded]
        long cumLoaded = 0;
        long maxLoadedClasses = -1;
        // OOS class histogram (all samples)
        Map<String, Integer> oosClasses = new HashMap<>();
        long nOos = 0;
        long nOosWithReferrer = 0;

        try (RecordingFile rf = new RecordingFile(file)) {
            while (rf.hasMoreEvents()) {
                RecordedEvent e = rf.readEvent();
                String type = e.getEventType().getName();
                switch (type) {
                    case "jdk.GCHeapSummary":
                    case "jdk.PSHeapSummary":
                    case "jdk.G1HeapSummary": {
                        // JMC HEAP_SUMMARY filter is jdk.GCHeapSummary; the collector-specific
                        // subtypes are duplicates in this recording, so only count GCHeapSummary.
                        if (!"jdk.GCHeapSummary".equals(type)) {
                            break;
                        }
                        String when = str(e, "when");
                        if (!"After GC".equals(when)) {
                            break;
                        }
                        long raw = lng(e, "heapUsed", -1);
                        if (raw < 0) {
                            break;
                        }
                        AfterGc g = new AfterGc();
                        g.timeSec = endTimeSec(e);
                        g.memMiB = raw / (1024L * 1024L);
                        g.rawMiB = raw / (1024.0 * 1024.0);
                        afterGc.add(g);
                        break;
                    }
                    case "jdk.ClassLoad": {
                        nClassLoad++;
                        cumLoaded++;
                        classLoadEvents.add(new long[]{startTimeSec(e), cumLoaded});
                        break;
                    }
                    case "jdk.ClassUnload": {
                        nClassUnload++;
                        cumLoaded = Math.max(0, cumLoaded - 1);
                        classLoadEvents.add(new long[]{startTimeSec(e), cumLoaded});
                        break;
                    }
                    case "jdk.ClassLoadingStatistics": {
                        nClassLoadingStats++;
                        long lc = lng(e, "loadedClassCount", -1);
                        if (lc >= 0) {
                            maxLoadedClasses = Math.max(maxLoadedClasses, lc);
                        }
                        break;
                    }
                    case "jdk.YoungGarbageCollection": {
                        nYoungGc++;
                        break;
                    }
                    case "jdk.OldGarbageCollection": {
                        nOldGc++;
                        break;
                    }
                    case "jdk.GarbageCollection": {
                        nGarbageCollection++;
                        String nm = str(e, "name");
                        gcNames.merge(nm == null ? "?" : nm, 1, Integer::sum);
                        break;
                    }
                    case "jdk.OldObjectSample": {
                        nOos++;
                        String cls = sampleClassName(obj(e, "object"));
                        oosClasses.merge(cls, 1, Integer::sum);
                        RecordedObject ob = obj(e, "object");
                        if (ob != null && obj(ob, "referrer") != null) {
                            nOosWithReferrer++;
                        }
                        break;
                    }
                    default:
                        break;
                }
            }
        }

        // ---- postWarmupTime (strict, JMC) ----
        // JMC: max over ClassLoadingStatistics.loadedClassCount, limit = 0.9*max,
        // then min START_TIME among statistics with loadedClassCount > limit.
        Double postWarmupTimeSecStrict = null;
        boolean hasClassLoadingStatistics = nClassLoadingStats > 0;
        if (hasClassLoadingStatistics) {
            // Re-read pass for correctness of the 90% limit (max needed first).
            double limit = CLASSES_LOADED_PERCENT * maxLoadedClasses;
            try (RecordingFile rf = new RecordingFile(file)) {
                while (rf.hasMoreEvents()) {
                    RecordedEvent e = rf.readEvent();
                    if (!"jdk.ClassLoadingStatistics".equals(e.getEventType().getName())) {
                        continue;
                    }
                    long lc = lng(e, "loadedClassCount", -1);
                    if (lc > limit) {
                        double t = epochSec(e.getStartTime());
                        if (postWarmupTimeSecStrict == null || t < postWarmupTimeSecStrict) {
                            postWarmupTimeSecStrict = t;
                        }
                    }
                }
            }
        }

        // ---- postWarmupTime (reconstructed from ClassLoad/ClassUnload) ----
        // Faithful reconstruction of "loadedClassCount over time" when the periodic
        // jdk.ClassLoadingStatistics event is absent: cumulative loads - unloads.
        double reconstructedLimit = CLASSES_LOADED_PERCENT * cumLoaded;
        Double postWarmupTimeSecRecon = null;
        for (long[] ev : classLoadEvents) {
            if (ev[1] > reconstructedLimit) {
                double t = ev[0];
                if (postWarmupTimeSecRecon == null || t < postWarmupTimeSecRecon) {
                    postWarmupTimeSecRecon = t;
                }
            }
        }

        // ---- least squares slope (exact transcription) ----
        double slope = leastSquareMemory(afterGc);

        // ---- postWarmupHeapSize & score ----
        long firstAfterTime = afterGc.isEmpty() ? -1 : afterGc.get(0).timeSec;
        Double postWarmupHeapStrict = firstHeapAtOrAfter(afterGc, postWarmupTimeSecStrict);
        Double postWarmupHeapRecon = firstHeapAtOrAfter(afterGc, postWarmupTimeSecRecon);
        List<Long> mems = new ArrayList<>();
        for (AfterGc g : afterGc) {
            mems.add(g.memMiB);
        }
        long minHeap = mems.stream().mapToLong(Long::longValue).min().orElse(-1);
        long maxHeap = mems.stream().mapToLong(Long::longValue).max().orElse(-1);

        StringBuilder out = new StringBuilder();
        out.append("{");
        out.append("\"file\":").append(qs(file.toString()));
        out.append(",\"events\":{")
                .append("\"afterGc\":").append(afterGc.size())
                .append(",\"nClassLoad\":").append(nClassLoad)
                .append(",\"nClassUnload\":").append(nClassUnload)
                .append(",\"nClassLoadingStatistics\":").append(nClassLoadingStats)
                .append(",\"nYoungGarbageCollection\":").append(nYoungGc)
                .append(",\"nOldGarbageCollection\":").append(nOldGc)
                .append(",\"nGarbageCollection\":").append(nGarbageCollection)
                .append(",\"nOldObjectSample\":").append(nOos)
                .append("}");

        out.append(",\"warmup\":{")
                .append("\"hasClassLoadingStatistics\":").append(hasClassLoadingStatistics)
                .append(",\"maxLoadedClassesStats\":").append(maxLoadedClasses)
                .append(",\"maxLoadedClassesRecon\":").append(cumLoaded)
                .append(",\"postWarmupTimeSecStrict\":").append(num(postWarmupTimeSecStrict))
                .append(",\"postWarmupTimeSecRecon\":").append(num(postWarmupTimeSecRecon))
                .append(",\"postWarmupHeapMiBStrict\":").append(num(postWarmupHeapStrict))
                .append(",\"postWarmupHeapMiBRecon\":").append(num(postWarmupHeapRecon))
                .append("}");

        out.append(",\"regression\":{")
                .append("\"n\":").append(afterGc.size())
                .append(",\"slopeMiBps\":").append(slope)
                .append(",\"firstAfterGcTimeSec\":").append(firstAfterTime)
                .append(",\"minAfterGcHeapMiB\":").append(minHeap)
                .append(",\"maxAfterGcHeapMiB\":").append(maxHeap)
                .append("}");

        // Down-sampled (actually complete) After-GC series: [seconds since first, raw MiB]
        out.append(",\"series\":[");
        for (int i = 0; i < afterGc.size(); i++) {
            if (i > 0) {
                out.append(",");
            }
            AfterGc g = afterGc.get(i);
            out.append("[").append(g.timeSec - firstAfterTime).append(",").append(g.rawMiB).append("]");
        }
        out.append("]");

        out.append(",\"score\":{");
        out.append("\"toPostWarmupHeapRecon\":").append(scoreJson(slope, postWarmupHeapRecon));
        out.append(",\"toPostWarmupHeapStrict\":").append(scoreJson(slope, postWarmupHeapStrict));
        out.append(",\"toMinAfterGcHeap\":").append(scoreJson(slope, minHeap > 0 ? (double) minHeap : null));
        out.append(",\"toMaxAfterGcHeap\":").append(scoreJson(slope, maxHeap > 0 ? (double) maxHeap : null));
        out.append("}");

        // JMC gate
        long nYoungRecon = gcNames.getOrDefault("G1New", 0) + gcNames.getOrDefault("G1Young", 0);
        long nOldRecon = nGarbageCollection - nYoungRecon; // G1Old/G1Full/... = non-young
        out.append(",\"gate\":{")
                .append("\"youngCollections\":").append(nYoungGc)
                .append(",\"oldCollections\":").append(nOldGc)
                .append(",\"tooFewEvents_gcGate\":").append(nOldGc == 0 && nYoungGc <= YOUNG_COLLECTION_THRESHOLD)
                .append(",\"scoreCappedAt74\":").append(nOldGc == 0)
                .append(",\"gcNames\":").append(mapJson(gcNames))
                .append(",\"youngRecon\":").append(nYoungRecon)
                .append(",\"oldRecon\":").append(nOldRecon)
                .append(",\"tooFewEvents_gcGateRecon\":").append(nOldRecon == 0 && nYoungRecon <= YOUNG_COLLECTION_THRESHOLD)
                .append(",\"scoreCappedAt74Recon\":").append(nOldRecon == 0)
                .append("}");

        // OOS balance score (branch taken when there are no referrer chains)
        out.append(",\"oos\":{")
                .append("\"sampleCount\":").append(nOos)
                .append(",\"withReferrer\":").append(nOosWithReferrer)
                .append(",\"distinctClasses\":").append(oosClasses.size())
                .append(",\"balanceScore\":").append(balanceScore(oosClasses))
                .append(",\"topClasses\":").append(topClasses(oosClasses, 8))
                .append("}");

        out.append("}");
        return out.toString();
    }

    // ---------------------------------------------------------------- JMC formulas

    /** Exact transcription of RulesToolkit.leastSquareMemory. */
    static double leastSquareMemory(List<AfterGc> items) {
        double sumX = 0, sumY = 0, sumX2 = 0, sumXY = 0, num = 0;
        double startTime = 0;
        for (AfterGc item : items) {
            long time = item.timeSec;
            long mem = item.memMiB;
            if (num == 0) {
                startTime = time;
            }
            time -= startTime;
            sumX += time;
            sumY += mem;
            sumX2 += (double) time * time;
            sumXY += (double) time * mem;
            num++;
        }
        double denom = num * sumX2 - sumX * sumX;
        double value = denom == 0 ? 0 : (num * sumXY - sumX * sumY) / denom;
        return Double.isNaN(value) ? 0 : value;
    }

    /** RulesToolkit.mapExp100(value, x1) = mapExp(value, 100, x1, 75). */
    static double mapExp100(double value, double x1) {
        if (value < 0) {
            return 0;
        }
        double ceiling = 100, y1 = 75;
        double k = Math.log(1 - y1 / ceiling) / x1;
        return ceiling * (1 - Math.exp(k * value));
    }

    /** RulesToolkit.calculateBalanceScore for a class->count map (IntEntry ascending). */
    static double balanceScore(Map<String, Integer> histogram) {
        List<Integer> counts = new ArrayList<>(histogram.values());
        counts.sort(null); // ascending
        long total = 0;
        for (int c : counts) {
            total += c;
        }
        if (total == 0) {
            return 0;
        }
        double score = 0;
        for (int i = counts.size() - 1; i >= 0; i--) {
            int index = counts.size() - i; // rank, 1-based from largest count
            score += ((double) counts.get(i)) / total / index;
        }
        return score;
    }

    static String scoreJson(double slope, Double heapMiB) {
        if (heapMiB == null || heapMiB <= 0) {
            return "null";
        }
        double relative = slope / heapMiB; // (MiB/s)/MiB = 1/s
        double score = mapExp100(relative, PERCENT_OF_HEAP_INCREASE_PER_SECOND);
        return "{\"relativePerSec\":" + relative + ",\"score\":" + score
                + ",\"severity\":\"" + severityName(score) + "\"}";
    }

    static String severityName(double score) {
        if (score >= 75) {
            return "WARNING";
        }
        if (score >= 25) {
            return "INFO";
        }
        if (score >= 0) {
            return "OK";
        }
        return "NA";
    }

    // ---------------------------------------------------------------- helpers

    static Double firstHeapAtOrAfter(List<AfterGc> afterGc, Double t) {
        if (t == null) {
            return null;
        }
        for (AfterGc g : afterGc) {
            if (g.timeSec >= t) {
                return g.rawMiB;
            }
        }
        return null;
    }

    static long endTimeSec(RecordedEvent e) {
        Instant t = e.getStartTime();
        try {
            if (e.hasField("duration")) {
                t = t.plus(e.getDuration());
            }
        } catch (Throwable ignored) {
            // no duration
        }
        return t.getEpochSecond();
    }

    static long startTimeSec(RecordedEvent e) {
        return e.getStartTime().getEpochSecond();
    }

    static double epochSec(Instant i) {
        return i.getEpochSecond() + i.getNano() / 1e9;
    }

    static String sampleClassName(RecordedObject object) {
        try {
            if (object == null) {
                return "unknown";
            }
            Object type = object.hasField("type") ? object.getValue("type") : null;
            if (type instanceof RecordedClass) {
                return ((RecordedClass) type).getName();
            }
            String d = str(object, "description");
            if (d != null) {
                int i = d.indexOf("Class Name: ");
                return i >= 0 ? d.substring(i + "Class Name: ".length()).trim() : d.trim();
            }
        } catch (Throwable ignored) {
            // fall through
        }
        return "unknown";
    }

    static String mapJson(Map<String, Integer> m) {
        StringBuilder sb = new StringBuilder("{");
        boolean first = true;
        for (Map.Entry<String, Integer> e : m.entrySet()) {
            if (!first) {
                sb.append(",");
            }
            first = false;
            sb.append(qs(e.getKey())).append(":").append(e.getValue());
        }
        return sb.append("}").toString();
    }

    static String topClasses(Map<String, Integer> histogram, int k) {
        List<Map.Entry<String, Integer>> es = new ArrayList<>(histogram.entrySet());
        es.sort((a, b) -> Integer.compare(b.getValue(), a.getValue()));
        StringBuilder sb = new StringBuilder("[");
        for (int i = 0; i < Math.min(k, es.size()); i++) {
            if (i > 0) {
                sb.append(",");
            }
            sb.append("[").append(qs(es.get(i).getKey())).append(",").append(es.get(i).getValue()).append("]");
        }
        return sb.append("]").toString();
    }

    static long lng(RecordedObject o, String field, long dflt) {
        try {
            if (o == null || !o.hasField(field)) {
                return dflt;
            }
            Object v = o.getValue(field);
            return v instanceof Number ? ((Number) v).longValue() : dflt;
        } catch (Throwable t) {
            return dflt;
        }
    }

    static String str(RecordedObject o, String field) {
        try {
            if (o == null || !o.hasField(field)) {
                return null;
            }
            Object v = o.getValue(field);
            return v == null ? null : v.toString();
        } catch (Throwable t) {
            return null;
        }
    }

    static RecordedObject obj(RecordedObject o, String field) {
        try {
            if (o == null || !o.hasField(field)) {
                return null;
            }
            Object v = o.getValue(field);
            return v instanceof RecordedObject ? (RecordedObject) v : null;
        } catch (Throwable t) {
            return null;
        }
    }

    static String num(Double d) {
        return d == null ? "null" : d.toString();
    }

    static String qs(String s) {
        StringBuilder sb = new StringBuilder("\"");
        for (int i = 0; i < s.length(); i++) {
            char c = s.charAt(i);
            switch (c) {
                case '"': sb.append("\\\""); break;
                case '\\': sb.append("\\\\"); break;
                case '\n': sb.append("\\n"); break;
                case '\r': sb.append("\\r"); break;
                case '\t': sb.append("\\t"); break;
                default:
                    if (c < 0x20) {
                        sb.append(String.format("\\u%04x", (int) c));
                    } else {
                        sb.append(c);
                    }
            }
        }
        return sb.append("\"").toString();
    }
}
