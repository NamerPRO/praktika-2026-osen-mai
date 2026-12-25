package apps.a_bullet_straight_to_the_heart_controlling_stake;

import lab.appkit.App;
import lab.appkit.AppDefinition;
import lab.appkit.GrowthProfile;

/** ABSTH_HEAP_BENIGN_04: Bounded fill to 64 MiB (8 KiB chunks), then no further retention (plateau) */
public final class HeapBenign04 {
    private HeapBenign04() { }

    public static void main(String[] args) {
        App.run(define());
    }

    public static AppDefinition define() {
        return AppDefinition.of("ABSTH_HEAP_BENIGN_04", "benign", "bounded_fill_plateau")
                .description("Bounded fill to 64 MiB (8 KiB chunks), then no further retention (plateau)")
                .expected("Heap live set ramps for ~124 s to 64 MiB and then stays flat")
                .expectedGrowthPattern("ramp_then_plateau")
                .expectedMemoryDomain("heap")
                .expectedDetection("Bounded ramp followed by long plateau")
                .retentionMechanism("Hard 64 MiB byte budget; allocations stop once the budget is reached")
                .classificationRationale("The live set has an explicit upper bound, eviction, expiry, full release, or reuse path.")
                .leakTypes("")
                .combination("AbsthBaseChurn+AbsthHeapMech.BoundedFill")
                .param("churnKiB", 84)
                .param("serviceMs", 14.0)
                .param("valueBytes", 8192)
                .param("maxMiB", 64.0)
                .profile(GrowthProfile.constant())
                .load(66.0, 8.0)
                .seed(41004L)
                .mechanism(AbsthBaseChurn::new)
                .mechanism(AbsthHeapMech.BoundedFill::new)
                .build();
    }
}
