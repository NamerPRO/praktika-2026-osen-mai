import java.lang.management.ManagementFactory;
import java.lang.ref.SoftReference;
import java.nio.file.Files;
import java.nio.file.Path;
import java.time.Duration;
import java.util.HashMap;
import java.util.Map;

import javax.management.MBeanServer;
import javax.management.ObjectName;

import jdk.jfr.Configuration;
import jdk.jfr.Recording;
import jdk.jfr.consumer.RecordedEvent;
import jdk.jfr.consumer.RecordedObject;
import jdk.jfr.consumer.RecordingFile;

/**
 * Зонд: при каких условиях jdk.OldObjectSample несёт РЕАЛЬНЫЕ цепочки
 * удержания (поле referrer у OldObject) и GC-корни, а не N/A.
 *
 * Режимы (первый аргумент; длительность — второй, сек, по умолчанию 30):
 *   plain        — просто enable (как стенд сейчас; ожидаемо без цепочек);
 *   budget:<str> — enable с cutoff=<str> («1 h», «infinity»);
 *   default      — встроенная конфигурация default.jfc;
 *   selfjcmd     — DiagnosticCommandMBean: JFR.dump path-to-gc-roots=true
 *                  (боевой путь jcmd из того же JVM).
 *
 * Нагрузка: статическая HashMap с byte[] (прямое удержание) + HashMap с
 * SoftReference (как SoftRefRelease) + чурн для естественных молодых GC.
 */
public class ProbeOOSChain {
    static final HashMap<String, byte[]> plainMap = new HashMap<>();
    static final HashMap<String, SoftReference<byte[]>> softCache = new HashMap<>();

    public static void main(String[] args) throws Exception {
        String mode = args.length > 0 ? args[0] : "plain";
        int dur = args.length > 1 ? Integer.parseInt(args[1]) : 30;
        Path tmp = Files.createTempFile("oos-chain", ".jfr");
        Files.deleteIfExists(tmp);

        Recording r = new Recording();
        r.setName("probe");
        r.setToDisk(true);
        switch (mode) {
            case "default" -> r.setSettings(Configuration.getConfiguration("default").getSettings());
            case "plain" -> {
                r.enable("jdk.OldObjectSample");
                r.enable("jdk.GarbageCollection");
            }
            case "selfjcmd" -> {
                r.enable("jdk.OldObjectSample");
                r.enable("jdk.GarbageCollection");
            }
            default -> {
                if (mode.startsWith("budget:")) {
                    // cutoff — БЮДЖЕТ ВРЕМЕНИ поиска пути к GC-корню
                    // (0 ns = не искать вовсе).
                    r.enable("jdk.OldObjectSample").with("cutoff", mode.substring("budget:".length()));
                } else {
                    throw new IllegalArgumentException("режим: plain | budget:<str> | default | selfjcmd");
                }
                r.enable("jdk.GarbageCollection");
            }
        }
        r.start();

        for (int t = 0; t < dur; t++) {
            for (int i = 0; i < 64; i++) {
                plainMap.put("p" + (i % 256), new byte[64 * 1024]);
                softCache.put("s" + (i % 256), new SoftReference<>(new byte[64 * 1024]));
                @SuppressWarnings("unused")
                byte[] churn = new byte[256 * 1024];
            }
            Thread.sleep(100);
        }
        // «Свежая» нагрузка перед финалом — чтобы были живые образцы.
        for (int i = 0; i < 256; i++) {
            plainMap.put("e" + (i % 128), new byte[64 * 1024]);
            softCache.put("es" + (i % 128), new SoftReference<>(new byte[64 * 1024]));
        }
        Thread.sleep(700);

        System.out.println("MODE=" + mode + " dur=" + dur + "s");
        Map<String, String> settings = new HashMap<>();
        for (Map.Entry<String, String> e : r.getSettings().entrySet()) {
            if (e.getKey().contains("OldObjectSample")) {
                settings.put(e.getKey(), e.getValue());
            }
        }
        System.out.println("SETTINGS: " + settings);

        if ("selfjcmd".equals(mode)) {
            MBeanServer mbs = ManagementFactory.getPlatformMBeanServer();
            ObjectName on = new ObjectName("com.sun.management:type=DiagnosticCommand");
            String[] dargs = {
                    "name=" + r.getName(),
                    "filename=" + tmp.toString(),
                    "path-to-gc-roots=true"
            };
            Object res = mbs.invoke(on, "jfrDump", new Object[]{dargs},
                    new String[]{String[].class.getName()});
            System.out.println("jfrDump -> " + res);
            readAndReport(tmp);
            Files.deleteIfExists(tmp);
            r.stop();
            r.close();
            return;
        }

        r.stop();
        r.dump(tmp);
        r.close();
        readAndReport(tmp);
        Files.deleteIfExists(tmp);
    }

    /** Разобрать файл и напечатать глубины цепочек, примеры и сырые структуры. */
    private static void readAndReport(Path tmp) throws Exception {
        int n = 0;
        Map<Integer, Integer> depthHist = new HashMap<>();
        String example = null;
        String exampleSoft = null;
        int shownRaw = 0;
        try (RecordingFile rf = new RecordingFile(tmp)) {
            while (rf.hasMoreEvents()) {
                RecordedEvent e = rf.readEvent();
                if (!"jdk.OldObjectSample".equals(e.getEventType().getName())) {
                    continue;
                }
                n++;
                int depth = 0;
                StringBuilder chain = new StringBuilder();
                RecordedObject cur = e.hasField("object") && e.getValue("object") instanceof RecordedObject
                        ? (RecordedObject) e.getValue("object") : null;
                while (cur != null) {
                    chain.append(classNameOf(cur));
                    RecordedObject ref = cur.hasField("referrer") && cur.getValue("referrer") instanceof RecordedObject
                            ? (RecordedObject) cur.getValue("referrer") : null;
                    if (ref == null) {
                        break;
                    }
                    String field = fieldNameOf(ref);
                    chain.append(field.isEmpty() ? " <- " : " <- ." + field + " <- ");
                    cur = ref.hasField("object") && ref.getValue("object") instanceof RecordedObject
                            ? (RecordedObject) ref.getValue("object") : null;
                    depth++;
                    if (depth > 12) {
                        break;
                    }
                }
                depthHist.merge(depth, 1, Integer::sum);
                if (example == null && depth >= 2) {
                    example = chain.toString();
                }
                if (exampleSoft == null && chain.toString().contains("SoftReference")) {
                    exampleSoft = chain.toString();
                }
                if (shownRaw < 2) {
                    Object root = e.hasField("root") ? e.getValue("root") : null;
                    System.out.println("--- sample raw: root=" + root
                            + " object=" + (cur != null ? cur : "(chain выше)"));
                    shownRaw++;
                }
            }
        }
        System.out.println("samples=" + n);
        System.out.println("referrer depth histogram: " + depthHist);
        System.out.println("example chain (depth>=2): " + example);
        System.out.println("example chain with SoftReference: " + exampleSoft);
    }

    private static String classNameOf(RecordedObject oldObject) {
        try {
            Object t = oldObject.getValue("type");
            if (t instanceof jdk.jfr.consumer.RecordedClass) {
                return ((jdk.jfr.consumer.RecordedClass) t).getName();
            }
            String d = String.valueOf(oldObject.getValue("description"));
            int i = d.indexOf("Class Name: ");
            return i >= 0 ? d.substring(i + "Class Name: ".length()) : d;
        } catch (Throwable t) {
            return "?";
        }
    }

    private static String fieldNameOf(RecordedObject reference) {
        try {
            if (reference.hasField("field") && reference.getValue("field") instanceof RecordedObject) {
                RecordedObject f = (RecordedObject) reference.getValue("field");
                Object name = f.hasField("name") ? f.getValue("name") : null;
                return name == null ? "" : String.valueOf(name);
            }
        } catch (Throwable t) {
            // имя поля может отсутствовать (массив/стек)
        }
        return "";
    }
}