package apps.a_bullet_straight_to_the_heart_controlling_stake;

import lab.appkit.App;
import lab.appkit.AppDefinition;
import lab.appkit.GrowthProfile;

/** ABSTH_HEAP_BENIGN_06: Load transient cycles: fill to 32 MiB (reached ~64 s), hold to 450 s, clear completely, repeat with 900 s period */
public final class HeapBenign06 {
    private HeapBenign06() { }

    public static void main(String[] args) {
        App.run(define());
    }

    public static AppDefinition define() {
        return AppDefinition.of("ABSTH_HEAP_BENIGN_06", "benign", "load_transient_cycles")
                .description("Load transient cycles: fill to 32 MiB (reached ~64 s), hold to 450 s, clear completely, repeat with 900 s period")
                .expected("Heap rises to bounded 32 MiB, holds, then drops to baseline each cycle")
                .expectedGrowthPattern("sawtooth")
                .expectedMemoryDomain("heap")
                .expectedDetection("Bounded sawtooth with full releases; no sustained growth")
                .retentionMechanism("Explicit full clear every cycle followed by a bounded refill; peak live set capped at 32 MiB")
                .classificationRationale("The live set has an explicit upper bound, eviction, expiry, full release, or reuse path.")
                .leakTypes("")
                .combination("AbsthBaseChurn+AbsthHeapMech.TransientCycles")
                .param("churnKiB", 80)
                .param("serviceMs", 14.0)
                .param("valueBytes", 8192)
                .param("maxMiB", 32.0)
                .param("cyclePeriodSec", 900)
                .param("fillSec", 300)
                .param("holdSec", 150)
                .profile(GrowthProfile.constant())
                .load(64.0, 7.0)
                .seed(41006L)
                .mechanism(AbsthBaseChurn::new)
                .mechanism(AbsthHeapMech.TransientCycles::new)
                .build();
    }
}
