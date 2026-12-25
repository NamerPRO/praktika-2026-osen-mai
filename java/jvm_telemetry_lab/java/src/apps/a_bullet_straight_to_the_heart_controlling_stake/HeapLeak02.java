package apps.a_bullet_straight_to_the_heart_controlling_stake;

import lab.appkit.App;
import lab.appkit.AppDefinition;
import lab.appkit.GrowthProfile;

/** ABSTH_HEAP_LEAK_02: Slow linear heap leak: unique string keys in a strong HashMap, 640 B payload per request */
public final class HeapLeak02 {
    private HeapLeak02() { }

    public static void main(String[] args) {
        App.run(define());
    }

    public static AppDefinition define() {
        return AppDefinition.of("ABSTH_HEAP_LEAK_02", "leak", "slow_heap_map_retention")
                .description("Slow linear heap leak: unique string keys in a strong HashMap, 640 B payload per request")
                .expected("Heap/OldGen grow steadily by about 43 MiB over 1800 s; no OOM")
                .expectedGrowthPattern("linear")
                .expectedMemoryDomain("heap")
                .expectedDetection("Positive OldGen/heap growth with map/key retention")
                .retentionMechanism("Every request inserts a unique key and payload into a strong HashMap that is never cleared")
                .classificationRationale("Application-owned strong references have no release path; OldGen grows over the window.")
                .leakTypes("MapUniqueKeyRetention")
                .combination("AbsthBaseChurn+AbsthHeapMech.MapUniqueKeyRetention")
                .param("churnKiB", 22)
                .param("serviceMs", 0.0)
                .param("payloadBytes", 640)
                .profile(GrowthProfile.constant())
                .load(34.0, 4.0)
                .seed(42002L)
                .mechanism(AbsthBaseChurn::new)
                .mechanism(AbsthHeapMech.MapUniqueKeyRetention::new)
                .build();
    }
}
