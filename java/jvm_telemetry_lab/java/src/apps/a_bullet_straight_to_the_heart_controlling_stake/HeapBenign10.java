package apps.a_bullet_straight_to_the_heart_controlling_stake;

import lab.appkit.App;
import lab.appkit.AppDefinition;
import lab.appkit.GrowthProfile;

/** ABSTH_HEAP_BENIGN_10: Fixed array pool: 32 x 1 MiB arrays allocated once and reused round-robin by requests */
public final class HeapBenign10 {
    private HeapBenign10() { }

    public static void main(String[] args) {
        App.run(define());
    }

    public static AppDefinition define() {
        return AppDefinition.of("ABSTH_HEAP_BENIGN_10", "benign", "fixed_array_pool_reuse")
                .description("Fixed array pool: 32 x 1 MiB arrays allocated once and reused round-robin by requests")
                .expected("Heap live set is flat and bounded (32 x 1 MiB arrays, ~64 MiB in G1 old regions) for the whole recording window")
                .expectedGrowthPattern("constant")
                .expectedMemoryDomain("heap")
                .expectedDetection("Flat bounded live set reused under high load")
                .retentionMechanism("Pool is allocated once and reused; no new arrays are retained during the window")
                .classificationRationale("The live set has an explicit upper bound, eviction, expiry, full release, or reuse path.")
                .leakTypes("")
                .combination("AbsthBaseChurn+AbsthHeapMech.FixedPoolReuse")
                .param("churnKiB", 104)
                .param("serviceMs", 14.0)
                .param("poolCount", 32)
                .param("chunkMiB", 1)
                .profile(GrowthProfile.constant())
                .load(70.0, 8.0)
                .seed(41010L)
                .mechanism(AbsthBaseChurn::new)
                .mechanism(AbsthHeapMech.FixedPoolReuse::new)
                .build();
    }
}
