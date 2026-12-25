package apps.a_bullet_straight_to_the_heart_controlling_stake;

import lab.appkit.App;
import lab.appkit.AppDefinition;
import lab.appkit.GrowthProfile;

/** ABSTH_HEAP_LEAK_11: Accelerating heap leak: retained bytes per request grow from 384 B by 0.5 B/s over the window */
public final class HeapLeak11 {
    private HeapLeak11() { }

    public static void main(String[] args) {
        App.run(define());
    }

    public static AppDefinition define() {
        return AppDefinition.of("ABSTH_HEAP_LEAK_11", "leak", "accelerating_heap_retention")
                .description("Accelerating heap leak: retained bytes per request grow from 384 B by 0.5 B/s over the window")
                .expected("Heap grows with a mildly convex trend to about 52 MiB net")
                .expectedGrowthPattern("accelerating")
                .expectedMemoryDomain("heap")
                .expectedDetection("Accelerating positive OldGen growth")
                .retentionMechanism("Per-request payload size increases with elapsed active time and every payload is retained")
                .classificationRationale("Application-owned strong references have no release path; OldGen grows over the window.")
                .leakTypes("AcceleratingRetentionLeak")
                .combination("AbsthBaseChurn+AbsthHeapMech.AcceleratingRetentionLeak")
                .param("churnKiB", 18)
                .param("serviceMs", 0.0)
                .param("baseBytes", 384)
                .param("growthBytesPerSec", 0.5)
                .param("maxBytes", 2048)
                .profile(GrowthProfile.constant())
                .load(34.0, 4.0)
                .seed(42011L)
                .mechanism(AbsthBaseChurn::new)
                .mechanism(AbsthHeapMech.AcceleratingRetentionLeak::new)
                .build();
    }
}
