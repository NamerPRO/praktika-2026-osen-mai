package apps.a_bullet_straight_to_the_heart_controlling_stake;

import lab.appkit.App;
import lab.appkit.AppDefinition;
import lab.appkit.GrowthProfile;

/** ABSTH_HEAP_BENIGN_15: Fixed 16 MiB slab allocated once plus bounded ring of 8192 x 1 KiB buffers (8 MiB), new ring item every 8th request */
public final class HeapBenign15 {
    private HeapBenign15() { }

    public static void main(String[] args) {
        App.run(define());
    }

    public static AppDefinition define() {
        return AppDefinition.of("ABSTH_HEAP_BENIGN_15", "benign", "fixed_slab_plus_bounded_ring")
                .description("Fixed 16 MiB slab allocated once plus bounded ring of 8192 x 1 KiB buffers (8 MiB), new ring item every 8th request")
                .expected("Ring fills within ~950 s; total live set plateaus around 24 MiB")
                .expectedGrowthPattern("ramp_then_plateau")
                .expectedMemoryDomain("heap")
                .expectedDetection("Bounded fill then plateau with fixed reusable slab")
                .retentionMechanism("Fixed slab plus evicting ring with explicit 8192-entry capacity bound; ring insertion limited to every 8th request")
                .classificationRationale("The live set has an explicit upper bound, eviction, expiry, full release, or reuse path.")
                .leakTypes("")
                .combination("AbsthBaseChurn+AbsthHeapSafeMech.FixedSlabPlusRing")
                .param("churnKiB", 100)
                .param("serviceMs", 14.0)
                .param("slabChunks", 8)
                .param("slabChunkMiB", 2)
                .param("ringValueBytes", 1024)
                .param("ringMaxEntries", 8192)
                .param("ringInsertEveryN", 8)
                .profile(GrowthProfile.constant())
                .load(69.0, 8.0)
                .seed(41015L)
                .mechanism(AbsthBaseChurn::new)
                .mechanism(AbsthHeapSafeMech.FixedSlabPlusRing::new)
                .build();
    }
}
