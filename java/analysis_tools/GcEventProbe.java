import java.nio.file.Files;
import java.nio.file.Path;
import java.util.HashMap;
import java.util.Map;

import jdk.jfr.Recording;
import jdk.jfr.consumer.RecordedEvent;
import jdk.jfr.consumer.RecordingFile;

/** Which GC event types does the default (G1) collector actually emit? */
public class GcEventProbe {
    public static void main(String[] args) throws Exception {
        Path tmp = Files.createTempFile("gcprobe", ".jfr");
        Files.deleteIfExists(tmp);
        Recording r = new Recording();
        r.setToDisk(true);
        r.enable("jdk.GCHeapSummary");
        r.enable("jdk.GarbageCollection");
        r.enable("jdk.G1GarbageCollection");
        r.enable("jdk.YoungGarbageCollection");
        r.enable("jdk.OldGarbageCollection");
        r.enable("jdk.ParallelOldGarbageCollection");
        r.enable("jdk.ClassLoadingStatistics");
        r.enable("jdk.YoungGarbageCollection");
        r.start();
        // churn + young GCs
        for (int i = 0; i < 200; i++) {
            byte[] b = new byte[256 * 1024];
            if (i % 16 == 0) {
                b = null;
            }
            @SuppressWarnings("unused")
            Object keep = b;
        }
        for (int i = 0; i < 5; i++) {
            System.gc();
            Thread.sleep(200);
        }
        r.stop();
        r.dump(tmp);
        r.close();

        Map<String, Integer> counts = new HashMap<>();
        Map<String, String> sampleName = new HashMap<>();
        try (RecordingFile rf = new RecordingFile(tmp)) {
            while (rf.hasMoreEvents()) {
                RecordedEvent e = rf.readEvent();
                String t = e.getEventType().getName();
                counts.merge(t, 1, Integer::sum);
                try {
                    if (e.hasField("name")) {
                        sampleName.putIfAbsent(t, String.valueOf(e.getValue("name")));
                    }
                } catch (Throwable ignored) {
                }
            }
        }
        for (String k : new String[]{"jdk.GCHeapSummary", "jdk.GarbageCollection", "jdk.G1GarbageCollection",
                "jdk.YoungGarbageCollection", "jdk.OldGarbageCollection", "jdk.ParallelOldGarbageCollection",
                "jdk.ClassLoadingStatistics"}) {
            System.out.println(k + " = " + counts.getOrDefault(k, 0)
                    + (sampleName.containsKey(k) ? "  (name=" + sampleName.get(k) + ")" : ""));
        }
        Files.deleteIfExists(tmp);
    }
}
