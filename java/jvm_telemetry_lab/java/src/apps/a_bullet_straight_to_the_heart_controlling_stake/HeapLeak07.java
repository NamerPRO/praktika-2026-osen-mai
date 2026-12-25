package apps.a_bullet_straight_to_the_heart_controlling_stake;

import lab.appkit.App;
import lab.appkit.AppDefinition;
import lab.appkit.GrowthProfile;

/** ABSTH_HEAP_LEAK_07: Slow heap leak: per-worker ThreadLocal lists accumulate 768 B payloads per request */
public final class HeapLeak07 {
    private HeapLeak07() { }

    public static void main(String[] args) {
        App.run(define());
    }

    public static AppDefinition define() {
        return AppDefinition.of("ABSTH_HEAP_LEAK_07", "leak", "threadlocal_worker_retention")
                .description("Slow heap leak: per-worker ThreadLocal lists accumulate 768 B payloads per request")
                .expected("Heap/OldGen grow steadily by about 49 MiB over 1800 s")
                .expectedGrowthPattern("linear")
                .expectedMemoryDomain("heap")
                .expectedDetection("Positive OldGen growth held by worker thread locals")
                .retentionMechanism("Each worker thread keeps an unbounded ArrayList in a ThreadLocal that is never cleared")
                .classificationRationale("Application-owned strong references have no release path; OldGen grows over the window.")
                .leakTypes("ThreadLocalRetentionLeak")
                .combination("AbsthBaseChurn+AbsthHeapMech.ThreadLocalRetentionLeak")
                .param("churnKiB", 18)
                .param("serviceMs", 0.0)
                .param("payloadBytes", 768)
                .profile(GrowthProfile.constant())
                .load(35.0, 5.0)
                .seed(42007L)
                .mechanism(AbsthBaseChurn::new)
                .mechanism(AbsthHeapMech.ThreadLocalRetentionLeak::new)
                .build();
    }
}
