package apps.a_bullet_straight_to_the_heart_controlling_stake;

import lab.appkit.App;
import lab.appkit.AppDefinition;
import lab.appkit.GrowthProfile;

/** ABSTH_HEAP_BENIGN_09: Scheduler-driven bounded warm-up: 256 KiB added each second until 48 MiB, then flat */
public final class HeapBenign09 {
    private HeapBenign09() { }

    public static void main(String[] args) {
        App.run(define());
    }

    public static AppDefinition define() {
        return AppDefinition.of("ABSTH_HEAP_BENIGN_09", "benign", "bounded_warmup_plateau")
                .description("Scheduler-driven bounded warm-up: 256 KiB added each second until 48 MiB, then flat")
                .expected("Heap warms up over ~192 s to 48 MiB and plateaus for the rest of the window")
                .expectedGrowthPattern("ramp_then_plateau")
                .expectedMemoryDomain("heap")
                .expectedDetection("Bounded warm-up then plateau")
                .retentionMechanism("Fixed 48 MiB cap on the warm-up slab; no allocations after cap is reached")
                .classificationRationale("The live set has an explicit upper bound, eviction, expiry, full release, or reuse path.")
                .leakTypes("")
                .combination("AbsthBaseChurn+AbsthHeapMech.BoundedWarmupStep")
                .param("churnKiB", 92)
                .param("serviceMs", 14.0)
                .param("chunkKiB", 256)
                .param("intervalMs", 1000)
                .param("maxMiB", 48)
                .profile(GrowthProfile.constant())
                .load(67.0, 8.0)
                .seed(41009L)
                .mechanism(AbsthBaseChurn::new)
                .mechanism(AbsthHeapMech.BoundedWarmupStep::new)
                .build();
    }
}
