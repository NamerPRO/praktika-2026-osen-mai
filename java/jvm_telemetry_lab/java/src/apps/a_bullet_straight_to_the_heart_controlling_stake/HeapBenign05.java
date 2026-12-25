package apps.a_bullet_straight_to_the_heart_controlling_stake;

import lab.appkit.App;
import lab.appkit.AppDefinition;
import lab.appkit.GrowthProfile;

/** ABSTH_HEAP_BENIGN_05: Bounded ring of 4096 SoftReference(1 KiB) entries; new soft entry every 8th request */
public final class HeapBenign05 {
    private HeapBenign05() { }

    public static void main(String[] args) {
        App.run(define());
    }

    public static AppDefinition define() {
        return AppDefinition.of("ABSTH_HEAP_BENIGN_05", "benign", "soft_reference_cache")
                .description("Bounded ring of 4096 SoftReference(1 KiB) entries; new soft entry every 8th request")
                .expected("Soft cache stays bounded (at most 4 MiB soft data, ~0.5 MiB/min allocation) and releases memory under pressure; no strong unbounded retention")
                .expectedGrowthPattern("sawtooth")
                .expectedMemoryDomain("heap")
                .expectedDetection("Soft-referenced occupancy oscillates/clears under heap pressure, no sustained growth")
                .retentionMechanism("Only SoftReference wrappers are retained in a bounded ring; JVM may clear referents under pressure; insertion limited to every 8th request")
                .classificationRationale("The live set has an explicit upper bound, eviction, expiry, full release, or reuse path.")
                .leakTypes("")
                .combination("AbsthBaseChurn+AbsthHeapSafeMech.SoftReferenceCache")
                .param("churnKiB", 64)
                .param("serviceMs", 14.0)
                .param("valueBytes", 1024)
                .param("maxEntries", 4096)
                .param("insertEveryN", 8)
                .profile(GrowthProfile.constant())
                .load(62.0, 7.0)
                .seed(41005L)
                .mechanism(AbsthBaseChurn::new)
                .mechanism(AbsthHeapSafeMech.SoftReferenceCache::new)
                .build();
    }
}
