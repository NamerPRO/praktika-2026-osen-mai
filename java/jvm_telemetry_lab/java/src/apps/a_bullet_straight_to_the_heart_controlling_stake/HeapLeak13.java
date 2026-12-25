package apps.a_bullet_straight_to_the_heart_controlling_stake;

import lab.appkit.App;
import lab.appkit.AppDefinition;
import lab.appkit.GrowthProfile;

/** ABSTH_HEAP_LEAK_13: Many small objects leak: every 12th request retains a batch of six 1 KiB objects */
public final class HeapLeak13 {
    private HeapLeak13() { }

    public static void main(String[] args) {
        App.run(define());
    }

    public static AppDefinition define() {
        return AppDefinition.of("ABSTH_HEAP_LEAK_13", "leak", "small_objects_batch_retention")
                .description("Many small objects leak: every 12th request retains a batch of six 1 KiB objects")
                .expected("Heap/OldGen grow steadily by about 35 MiB over 1800 s")
                .expectedGrowthPattern("linear")
                .expectedMemoryDomain("heap")
                .expectedDetection("Positive OldGen growth from many small retained objects")
                .retentionMechanism("Batches of six 1 KiB records are appended to a strong list every 12 requests")
                .classificationRationale("Application-owned strong references have no release path; OldGen grows over the window.")
                .leakTypes("SmallObjectsBatchLeak")
                .combination("AbsthBaseChurn+AbsthHeapMech.SmallObjectsBatchLeak")
                .param("churnKiB", 18)
                .param("serviceMs", 0.0)
                .param("objectBytes", 1024)
                .param("batchSize", 6)
                .param("everyNRequests", 12)
                .profile(GrowthProfile.constant())
                .load(36.0, 4.0)
                .seed(42013L)
                .mechanism(AbsthBaseChurn::new)
                .mechanism(AbsthHeapMech.SmallObjectsBatchLeak::new)
                .build();
    }
}
