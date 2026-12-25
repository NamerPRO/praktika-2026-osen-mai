package apps.a_bullet_straight_to_the_heart_controlling_stake;

import lab.appkit.App;
import lab.appkit.AppDefinition;
import lab.appkit.GrowthProfile;

/** ABSTH_HEAP_BENIGN_13: Slab bounded at 8 MiB; 1 KiB item added every 8th request; when full, oldest 25% of entries are dropped */
public final class HeapBenign13 {
    private HeapBenign13() { }

    public static void main(String[] args) {
        App.run(define());
    }

    public static AppDefinition define() {
        return AppDefinition.of("ABSTH_HEAP_BENIGN_13", "benign", "quarter_release_slab")
                .description("Slab bounded at 8 MiB; 1 KiB item added every 8th request; when full, oldest 25% of entries are dropped")
                .expected("Heap oscillates between about 6 and 8 MiB without sustained growth")
                .expectedGrowthPattern("sawtooth")
                .expectedMemoryDomain("heap")
                .expectedDetection("Bounded sawtooth with explicit releases")
                .retentionMechanism("At 8192 entries the oldest quarter is explicitly removed, bounding live memory; insertion limited to every 8th request")
                .classificationRationale("The live set has an explicit upper bound, eviction, expiry, full release, or reuse path.")
                .leakTypes("")
                .combination("AbsthBaseChurn+AbsthHeapSafeMech.HalfReleaseSlab")
                .param("churnKiB", 80)
                .param("serviceMs", 14.0)
                .param("valueBytes", 1024)
                .param("maxItems", 8192)
                .param("releaseFraction", 0.25)
                .param("insertEveryN", 8)
                .profile(GrowthProfile.constant())
                .load(66.0, 8.0)
                .seed(41013L)
                .mechanism(AbsthBaseChurn::new)
                .mechanism(AbsthHeapSafeMech.HalfReleaseSlab::new)
                .build();
    }
}
