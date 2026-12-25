package lab.telemetry;

import java.nio.file.Path;
import java.time.Duration;
import java.time.Instant;
import java.util.ArrayList;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;

import jdk.jfr.consumer.RecordedClass;
import jdk.jfr.consumer.RecordedEvent;
import jdk.jfr.consumer.RecordedObject;
import jdk.jfr.consumer.RecordingFile;

import lab.common.Json;

/**
 * Чтение JFR-записи экспериментального приложения и преобразование её в те
 * структуры пакета телеметрии, которые использует детектор (§6–§10 Final2.md):
 * GC-события (used/committed/old), паузы, Metaspace, загрузка/выгрузка классов,
 * выборки старых объектов (G2) и счётчики объектов (G3).
 *
 * <p>Все поля читаются защищённо: отсутствие события или поля на конкретном
 * JDK/сборщике фиксируется как предупреждение и не подменяется вымышленным
 * значением (§12, §22 Final2.md). Время — секунды эпохи; память — MiB.</p>
 */
public final class JfrReader {

    /** Результат разбора: ряды для пакета телеметрии. */
    public static final class JfrData {
        public final List<Map<String, Object>> gc = new ArrayList<>();
        public final List<Map<String, Object>> pauses = new ArrayList<>();
        public final List<Map<String, Object>> metaspace = new ArrayList<>();
        public final List<Map<String, Object>> classLoad = new ArrayList<>();
        public final List<Map<String, Object>> classUnload = new ArrayList<>();
        public final List<Map<String, Object>> oldSamples = new ArrayList<>();
        public final List<Map<String, Object>> objectCount = new ArrayList<>();
        public final List<String> warnings = new ArrayList<>();
        public final List<String> errors = new ArrayList<>();
        public int eventCount;
    }

    private JfrReader() {
    }

    /** Прочитать всю запись (окно измерения — весь файл). */
    public static JfrData read(Path file) {
        return read(file, 0.0);
    }

    /**
     * Прочитать JFR-запись, пропуская события раньше {@code sinceEpochSec}.
     *
     * <p>Окно измерения начинается с начала сбора телеметрии, а не с запуска JVM
     * (§4 Final2.md: прогрев JVM учитывается отдельно через {@code t_jvm}). События
     * читаются потоково, чтобы не держать в памяти весь (потенциально большой)
     * файл — на утечках он достигает сотен мегабайт.</p>
     */
    public static JfrData read(Path file, double sinceEpochSec) {
        JfrData d = new JfrData();
        if (file == null || !java.nio.file.Files.exists(file)) {
            d.errors.add("JFR_FILE_MISSING:" + file);
            return d;
        }

        // Промежуточные карты: gcId|when -> части GC-события.
        Map<String, Map<String, Object>> gcByKey = new LinkedHashMap<>();
        Map<Long, String> gcNames = new LinkedHashMap<>();
        // Срезы G3 (§8.1): t_k -> (objectClass -> запись). Все события
        // ObjectCount(ObjectCountAfterGC) с общим временем относятся к одному срезу
        // t_1 < ... < t_K; иначе каждое событие класса давало бы отдельный «срез»
        // с дублирующимся t_k и искажало b_c (§8.2) — а также взрывало TS по памяти.
        Map<Double, Map<String, Map<String, Object>>> countByTick = new LinkedHashMap<>();
        long classLoadCount = 0;
        long classUnloadCount = 0;
        boolean sawMeta = false;

        try (RecordingFile rf = new RecordingFile(file)) {
        while (rf.hasMoreEvents()) {
            RecordedEvent e = rf.readEvent();
            d.eventCount++;
            if (sinceEpochSec > 0 && epochSec(e.getStartTime()) < sinceEpochSec) {
                continue;   // событие до начала окна измерения
            }
            String type = e.getEventType().getName();
            try {
                switch (type) {
                    case "jdk.GCHeapSummary": {
                        Map<String, Object> g = Json.obj();
                        long gcId = lng(e, "gcId", -1);
                        String when = str(e, "when", "");
                        g.put("t", epochSec(e.getStartTime()));
                        g.put("gcId", gcId);
                        g.put("when", when);
                        g.put("heapUsedMiB", bytesToMiB(num(e, "heapUsed", Double.NaN)));
                        double committed = num(e, "heapCommitted", Double.NaN);
                        double reserved = Double.NaN;
                        RecordedObject space = obj(e, "heapSpace");
                        if (space != null) {
                            if (Double.isNaN(committed)) {
                                committed = num(space, "committedSize", Double.NaN);
                            }
                            reserved = num(space, "reservedSize", Double.NaN);
                        }
                        g.put("heapCommittedMiB", bytesToMiB(committed));
                        g.put("heapMaxMiB", bytesToMiB(reserved));
                        g.put("name", "");
                        g.put("space", null);
                        g.put("oldUsedMiB", Double.NaN);
                        g.put("oldMaxMiB", Double.NaN);
                        gcByKey.put(gcKey(gcId, when), g);
                        break;
                    }
                    case "jdk.PSHeapSummary":
                    case "jdk.G1HeapSummary": {
                        long gcId = lng(e, "gcId", -1);
                        String when = str(e, "when", "");
                        Map<String, Object> g = gcByKey.computeIfAbsent(gcKey(gcId, when), k -> {
                            Map<String, Object> n = Json.obj();
                            n.put("t", epochSec(e.getStartTime()));
                            n.put("gcId", gcId);
                            n.put("when", when);
                            n.put("heapUsedMiB", bytesToMiB(num(e, "heapUsed", Double.NaN)));
                            n.put("heapCommittedMiB", Double.NaN);
                            n.put("heapMaxMiB", Double.NaN);
                            n.put("name", "");
                            n.put("space", null);
                            n.put("oldUsedMiB", Double.NaN);
                            n.put("oldMaxMiB", Double.NaN);
                            return n;
                        });
                        // old gen used/max из области "old" (PS) либо oldUsedSize (G1).
                        double oldUsed = Double.NaN;
                        double oldMax = Double.NaN;
                        RecordedObject oldSpace = obj(e, "old");
                        if (oldSpace != null) {
                            oldUsed = num(oldSpace, "usedSize", Double.NaN);
                            oldMax = num(oldSpace, "reservedSize", Double.NaN);
                        }
                        double oldUsedSize = num(e, "oldUsedSize", Double.NaN);
                        if (!Double.isNaN(oldUsedSize)) {
                            oldUsed = oldUsedSize;
                        }
                        if (!Double.isNaN(oldUsed)) {
                            g.put("oldUsedMiB", bytesToMiB(oldUsed));
                        }
                        if (!Double.isNaN(oldMax)) {
                            g.put("oldMaxMiB", bytesToMiB(oldMax));
                        }
                        break;
                    }
                    case "jdk.GarbageCollection": {
                        long gcId = lng(e, "gcId", -1);
                        String name = str(e, "name", "GC");
                        gcNames.put(gcId, name);
                        Map<String, Object> p = Json.obj();
                        p.put("t", epochSec(e.getStartTime()));
                        p.put("gcId", gcId);
                        p.put("name", name);
                        p.put("durationSec", num(e, "duration", 0.0) / 1e9);
                        d.pauses.add(p);
                        break;
                    }
                    case "jdk.GCPhasePause": {
                        Map<String, Object> p = Json.obj();
                        p.put("t", epochSec(e.getStartTime()));
                        p.put("gcId", lng(e, "gcId", -1));
                        p.put("name", str(e, "name", "pause"));
                        p.put("durationSec", num(e, "duration", 0.0) / 1e9);
                        d.pauses.add(p);
                        break;
                    }
                    case "jdk.MetaspaceSummary": {
                        sawMeta = true;
                        Map<String, Object> m = Json.obj();
                        m.put("t", epochSec(e.getStartTime()));
                        double used = num(e, "used", Double.NaN);
                        double committed = num(e, "committed", Double.NaN);
                        double reserved = num(e, "reserved", Double.NaN);
                        RecordedObject ms = obj(e, "metaspace");
                        if (ms != null) {
                            if (Double.isNaN(used)) {
                                used = num(ms, "used", Double.NaN);
                            }
                            if (Double.isNaN(committed)) {
                                committed = num(ms, "committed", Double.NaN);
                            }
                            if (Double.isNaN(reserved)) {
                                reserved = num(ms, "reserved", Double.NaN);
                            }
                        }
                        m.put("usedMiB", bytesToMiB(used));
                        m.put("committedMiB", bytesToMiB(committed));
                        m.put("reservedMiB", bytesToMiB(reserved));
                        m.put("maxMiB", null);
                        d.metaspace.add(m);
                        break;
                    }
                    case "jdk.ClassLoad": {
                        classLoadCount++;
                        Map<String, Object> c = Json.obj();
                        c.put("t", epochSec(e.getStartTime()));
                        c.put("classCount", classLoadCount);
                        c.put("classesLoaded", 1);
                        d.classLoad.add(c);
                        break;
                    }
                    case "jdk.ClassUnload": {
                        classUnloadCount++;
                        Map<String, Object> c = Json.obj();
                        c.put("t", epochSec(e.getStartTime()));
                        c.put("classCount", classUnloadCount);
                        c.put("classesUnloaded", 1);
                        d.classUnload.add(c);
                        break;
                    }
                    case "jdk.OldObjectSample": {
                        // ДОКУМЕНТИРОВАННЫЙ ДЕФЕКТ (EXPERIMENT-1.md §2.3): у этого
                        // события НЕТ поля objectClass (имя класса — внутри поля
                        // object: object.type / object.description «Class Name: X»),
                        // а getValue() по timestamp/duration-полям отдаёт сырой
                        // Long (тики), из-за чего все записи получали
                        // objectClass="unknown", allocationTime=null, objectAgeSec=null
                        // (проверено зондом jdk.jfr.consumer: getInstant/getDuration
                        // возвращают корректные значения). Читаем типизированно,
                        // добавляем размер объекта и цепочку удержания (f24, §7):
                        // до 4 уровней object.referrer.
                        Map<String, Object> s = Json.obj();
                        s.put("t", epochSec(e.getStartTime()));
                        RecordedObject object = obj(e, "object");
                        s.put("objectClass", sampleClassName(object));
                        Instant alloc = instant(e, "allocationTime");
                        s.put("allocationTime", alloc == null ? null : epochSec(alloc));
                        Duration age = duration(e, "objectAge");
                        s.put("objectAgeSec", age == null ? null : age.toNanos() / 1e9);
                        double sizeBytes = num(e, "objectSize", Double.NaN);
                        s.put("objectSizeBytes", Double.isNaN(sizeBytes) ? null : sizeBytes);
                        s.put("lastKnownHeapUsageBytes", num(e, "lastKnownHeapUsage", 0.0));
                        s.put("arrayElements", lng(e, "arrayElements", -1));
                        s.put("referrerChain", referrerChain(object, 32));
                        s.put("retentionRoot", retentionRoot(e));
                        d.oldSamples.add(s);
                        break;
                    }
                    case "jdk.ObjectCount":
                    case "jdk.ObjectCountAfterGC": {
                        // Событие относится к срезу с общим временем наблюдения;
                        // внутри среза по каждому классу храним одну запись.
                        double tk = epochSec(e.getStartTime());
                        String cls = className(e, "objectClass");
                        Map<String, Map<String, Object>> byCls =
                                countByTick.computeIfAbsent(tk, k -> new LinkedHashMap<>());
                        Map<String, Object> entry = Json.obj();
                        entry.put("objectClass", cls);
                        entry.put("count", (long) num(e, "count", 0));
                        entry.put("totalSizeMiB", bytesToMiB(num(e, "totalSize", 0)));
                        byCls.put(cls, entry);
                        break;
                    }
                    default:
                        break;
                }
            } catch (Throwable t) {
                d.warnings.add("JFR_EVENT_SKIPPED:" + type + ":" + t);
            }
        }
        } catch (Throwable t) {
            // файл мог ещё дописываться приложением — сохраняем прочитанную часть
            d.errors.add("JFR_READ_FAILED_PARTIAL:" + t);
        }

        // Проставляем имена GC по gcId и добавляем события, для которых не было summary «After GC».
        for (Map<String, Object> g : gcByKey.values()) {
            Long id = g.get("gcId") instanceof Number ? ((Number) g.get("gcId")).longValue() : -1L;
            String nm = gcNames.get(id);
            if (nm != null) {
                g.put("name", nm);
            } else if (g.get("name") == null || ((String) g.get("name")).isEmpty()) {
                g.put("name", "GC");
            }
            d.gc.add(g);
        }
        if (d.gc.isEmpty()) {
            d.warnings.add("NO_GC_EVENTS_IN_JFR");
        }
        if (!sawMeta && d.metaspace.isEmpty()) {
            d.warnings.add("NO_METASPACE_SUMMARY_IN_JFR");
        }
        if (d.oldSamples.isEmpty()) {
            d.warnings.add("NO_OLD_OBJECT_SAMPLES");
        }
        // Материализуем срезы G3 в хронологическом порядке (t_1 < ... < t_K).
        for (Map.Entry<Double, Map<String, Map<String, Object>>> en : countByTick.entrySet()) {
            Map<String, Object> slice = Json.obj();
            slice.put("t", en.getKey());
            List<Object> entries = Json.arr();
            entries.addAll(en.getValue().values());
            slice.put("entries", entries);
            d.objectCount.add(slice);
        }
        return d;
    }

    // -------------------------------------------------------------- helpers

    private static String gcKey(long gcId, String when) {
        return gcId + "|" + when;
    }

    public static double epochSec(Instant i) {
        return i.getEpochSecond() + i.getNano() / 1e9;
    }

    private static double bytesToMiB(double bytes) {
        return Double.isNaN(bytes) ? Double.NaN : bytes / (1024.0 * 1024.0);
    }

    private static double num(RecordedObject o, String field, double dflt) {
        try {
            if (o == null || !o.hasField(field)) {
                return dflt;
            }
            Object v = o.getValue(field);
            if (v instanceof Number) {
                return ((Number) v).doubleValue();
            }
            return dflt;
        } catch (Throwable t) {
            return dflt;
        }
    }

    private static long lng(RecordedObject o, String field, long dflt) {
        double v = num(o, field, Double.NaN);
        return Double.isNaN(v) ? dflt : (long) v;
    }

    private static String str(RecordedObject o, String field, String dflt) {
        try {
            if (o == null || !o.hasField(field)) {
                return dflt;
            }
            Object v = o.getValue(field);
            return v == null ? dflt : v.toString();
        } catch (Throwable t) {
            return dflt;
        }
    }

    private static RecordedObject obj(RecordedObject o, String field) {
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

    private static Instant instant(RecordedObject o, String field) {
        // Типизированный доступор конвертирует тики в Instant; прежний вариант
        // с getValue() + instanceof на JDK 24 возвращал сырой Long → null.
        try {
            if (o == null || !o.hasField(field)) {
                return null;
            }
            return o.getInstant(field);
        } catch (Throwable t) {
            return null;
        }
    }

    private static Duration duration(RecordedObject o, String field) {
        try {
            if (o == null || !o.hasField(field)) {
                return null;
            }
            return o.getDuration(field);
        } catch (Throwable t) {
            return null;
        }
    }

    /**
     * Имя класса из поля {@code object} события {@code jdk.OldObjectSample}.
     * Структура: {@code address, type (Class), description («Class Name: X»),
     * referrer}. Сначала берём {@code type} (RecordedClass), при отсутствии —
     * парсим {@code description}.
     */
    private static String sampleClassName(RecordedObject object) {
        try {
            if (object == null) {
                return "unknown";
            }
            Object type = null;
            if (object.hasField("type")) {
                type = object.getValue("type");
            }
            if (type instanceof RecordedClass) {
                return ((RecordedClass) type).getName();
            }
            String descr = str(object, "description", null);
            if (descr != null) {
                int i = descr.indexOf("Class Name: ");
                if (i >= 0) {
                    return descr.substring(i + "Class Name: ".length()).trim();
                }
                return descr.trim();
            }
        } catch (Throwable ignored) {
            // структура события отличается — вернём unknown ниже
        }
        return "unknown";
    }

    /**
     * Цепочка удержания (f24, §7): класс выборки и последующие держатели,
     * прочитанные по полю {@code object.referrer}. Структура JFR-события:
     * {@code OldObject{address, type, description, referrer}}, где
     * {@code referrer} имеет тип {@code Reference{object: OldObject,
     * field:{name, modifiers}, array:{size, index}}} — то есть следующий
     * держатель лежит в {@code referrer.object}, а имя поля/индекс элемента —
     * в {@code referrer.field.name}/{@code referrer.array}. Прежний обход шёл по
     * несуществующему {@code referrer.referrer} и обрывался — цепочка всегда
     * имела длину 1 (только класс выборки).
     *
     * <p>Цепочки присутствуют только в снимке записи, снятом с
     * {@code path-to-gc-roots=true} (jcmd JFR.dump); штатный
     * {@code Recording.dump()} их не пишет — там {@code referrer = N/A}.</p>
     */
    private static List<String> referrerChain(RecordedObject object, int maxDepth) {
        List<String> chain = new ArrayList<>();
        try {
            RecordedObject cur = object;
            if (cur == null) {
                return chain;
            }
            // Нулевой элемент — сама выборка (объект-утечка).
            chain.add(sampleClassName(cur));
            for (int depth = 1; depth < maxDepth; depth++) {
                RecordedObject ref = obj(cur, "referrer");
                if (ref == null) {
                    break;
                }
                RecordedObject next = obj(ref, "object");
                if (next == null) {
                    break;
                }
                String label = referenceLabel(ref);
                chain.add((label.isEmpty() ? "" : label + " -> ") + sampleClassName(next));
                cur = next;
            }
        } catch (Throwable ignored) {
            // цепочка — диагностическая, не критична
        }
        return chain;
    }

    /**
     * Метка перехода «кто держит»: имя поля ({@code referrer.field.name}) или
     * индекс элемента массива ({@code referrer.array.index}). Пустая строка —
     * для ссылок без явного имени (например, из GC-корня).
     */
    private static String referenceLabel(RecordedObject ref) {
        try {
            RecordedObject f = obj(ref, "field");
            if (f != null) {
                String name = str(f, "name", null);
                if (name != null && !name.isBlank()) {
                    return name;
                }
            }
            RecordedObject arr = obj(ref, "array");
            if (arr != null) {
                long idx = lng(arr, "index", -1);
                long size = lng(arr, "size", -1);
                if (idx >= 0) {
                    return "[" + idx + (size >= 0 ? "/" + size : "") + "]";
                }
            }
        } catch (Throwable ignored) {
            // метка необязательна
        }
        return "";
    }

    /**
     * Описание GC-корня (поле {@code root}, тип {@code OldObjectGcRoot}).
     * Пусто — если корень не записан (штатный дамп без path-to-gc-roots).
     */
    private static String retentionRoot(RecordedEvent e) {
        try {
            RecordedObject root = obj(e, "root");
            if (root == null) {
                return "";
            }
            String type = str(root, "type", "");
            String system = str(root, "system", "");
            String desc = str(root, "description", "");
            String primary = (type.isEmpty() || "<unknown>".equals(type)) ? system : type;
            if (primary.isEmpty()) {
                primary = "root";
            }
            String s = primary;
            if (!system.isEmpty() && !system.equals(primary)) {
                s += "/" + system;
            }
            if (!desc.isEmpty()) {
                s += " (" + desc + ")";
            }
            return s;
        } catch (Throwable ignored) {
            return "";
        }
    }

    private static String className(RecordedEvent e, String field) {
        try {
            if (!e.hasField(field)) {
                return "unknown";
            }
            Object v = e.getValue(field);
            if (v instanceof RecordedClass) {
                return ((RecordedClass) v).getName();
            }
            return v == null ? "unknown" : v.toString();
        } catch (Throwable t) {
            return "unknown";
        }
    }
}
