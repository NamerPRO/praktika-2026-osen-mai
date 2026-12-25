import java.nio.file.Files;
import java.nio.file.Path;
import java.time.Duration;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import java.util.ArrayList;

import jdk.jfr.Recording;
import jdk.jfr.consumer.RecordedEvent;
import jdk.jfr.consumer.RecordingFile;

/**
 * A/B-эксперимент: доказательство механизма «включённые jdk.ObjectCount /
 * jdk.ObjectCountAfterGC порождают принудительные Full GC с инспекцией кучи
 * (cause = "Heap Inspection Initiated GC")».
 *
 * Режимы (первый аргумент):
 *   off            — ObjectCount не включается (контроль);
 *   on             — включаются без периода (как было в стенде);
 *   period:<sec>   — включаются с явным периодом (withPeriod).
 *
 * Дополнительные флаги (второй и третий аргументы, произвольный порядок):
 *   oos            — включить ещё jdk.OldObjectSample (как в стенде);
 *   dump:<ms>      — периодические дампы записи (как JfrController в стенде);
 *   heap задаётся JVM-ключом -Xmx снаружи (сравниваем 512m и дефолт).
 *
 * Программа сама аллоцирует (вращающееся окно живых массивов), сама пишет
 * JFR-запись и сама её разбирает: печатает счётчики GC по name/cause и число
 * событий ObjectCount. Никаких внешних инструментов не требуется.
 */
public class ABObjectCountGC {
    public static void main(String[] args) throws Exception {
        String mode = args.length > 0 ? args[0] : "on";
        int durationSec = 60;
        boolean oos = false;
        long dumpMs = 0;
        for (int a = 1; a < args.length; a++) {
            String f = args[a];
            if (f.startsWith("dump:")) {
                dumpMs = Long.parseLong(f.substring("dump:".length()));
            } else if ("oos".equals(f)) {
                oos = true;
            } else {
                durationSec = Integer.parseInt(f);
            }
        }

        Recording r = new Recording();
        r.setName("ab-" + mode);
        r.setToDisk(true);
        r.enable("jdk.GarbageCollection");
        String unsupported = null;
        if (mode.startsWith("period:")) {
            long sec = Long.parseLong(mode.substring("period:".length()));
            try {
                r.enable("jdk.ObjectCount").withPeriod(Duration.ofSeconds(sec));
                r.enable("jdk.ObjectCountAfterGC").withPeriod(Duration.ofSeconds(sec));
            } catch (Exception e) {
                unsupported = e.getClass().getSimpleName() + ": " + e.getMessage();
            }
        } else if ("on".equals(mode)) {
            r.enable("jdk.ObjectCount");
            r.enable("jdk.ObjectCountAfterGC");
        } else if (!"off".equals(mode)) {
            throw new IllegalArgumentException("mode: off | on | period:<sec>");
        }
        if (oos) {
            r.enable("jdk.OldObjectSample");
        }
        if (unsupported != null) {
            System.out.println("WITH_PERIOD_UNSUPPORTED " + unsupported);
        }

        r.start();
        Thread dumper = null;
        if (dumpMs > 0) {
            final long dumpEvery = dumpMs;
            final Recording rec = r;
            Path dumpPath = Files.createTempFile("ab-dumps-", ".jfr");
            Files.deleteIfExists(dumpPath);
            dumper = new Thread(() -> {
                while (true) {
                    try {
                        Thread.sleep(dumpEvery);
                        rec.dump(dumpPath);
                    } catch (InterruptedException e) {
                        return;
                    } catch (Throwable ignored) {
                        // дамп не критичен для эксперимента
                    }
                }
            }, "ab-dumper");
            dumper.setDaemon(true);
            dumper.start();
        }

        // Нагрузка: вращающееся окно живых объектов — молодые GC происходят
        // естественно, БЕЗ принудительных инспекций (если их никто не просит).
        int window = 96;
        byte[][] live = new byte[window][];
        long deadline = System.currentTimeMillis() + durationSec * 1000L;
        long allocBytes = 0;
        int i = 0;
        while (System.currentTimeMillis() < deadline) {
            live[i % window] = new byte[1024 * 1024];
            allocBytes += 1024 * 1024;
            i++;
            if (i % 8 == 0) {
                Thread.sleep(1);
            }
        }
        Thread.sleep(500);
        r.stop();
        if (dumper != null) {
            dumper.interrupt();
        }
        Path tmp = Files.createTempFile("ab-objectcount", ".jfr");
        r.dump(tmp);
        r.close();

        Map<String, Integer> names = new LinkedHashMap<>();
        Map<String, Integer> causes = new LinkedHashMap<>();
        List<String> inspectionTimes = new ArrayList<>();
        long objectCountEvents = 0;
        long objectCountTicks = 0;
        Double lastTick = null;
        try (RecordingFile rf = new RecordingFile(tmp)) {
            while (rf.hasMoreEvents()) {
                RecordedEvent e = rf.readEvent();
                String type = e.getEventType().getName();
                if ("jdk.GarbageCollection".equals(type)) {
                    String nm = e.getString("name");
                    String cs = e.hasField("cause") ? e.getString("cause") : "?";
                    names.merge(nm, 1, Integer::sum);
                    causes.merge(cs, 1, Integer::sum);
                    if (cs.contains("Heap Inspection")) {
                        inspectionTimes.add(String.valueOf(e.getStartTime()));
                    }
                } else if (type.endsWith("ObjectCount") || type.endsWith("ObjectCountAfterGC")) {
                    objectCountEvents++;
                    double t = e.getStartTime().getEpochSecond() + e.getStartTime().getNano() / 1e9;
                    if (lastTick == null || Math.abs(t - lastTick) > 0.001) {
                        objectCountTicks++;
                        lastTick = t;
                    }
                }
            }
        }
        Files.deleteIfExists(tmp);

        System.out.println("MODE=" + mode + " durationSec=" + durationSec
                + " oos=" + oos + " dumpMs=" + dumpMs
                + " xmx=" + (Runtime.getRuntime().maxMemory() / (1024 * 1024)) + "m"
                + " allocatedMiB=" + (allocBytes / (1024 * 1024)));
        System.out.println("GC names:   " + names);
        System.out.println("GC causes:  " + causes);
        System.out.println("inspectionFullGC=" + inspectionTimes.size());
        System.out.println("objectCount events=" + objectCountEvents
                + " distinctTicks=" + objectCountTicks);
    }
}