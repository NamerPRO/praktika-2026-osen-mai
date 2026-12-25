package apps.a_bullet_straight_to_the_heart_controlling_stake;

import lab.appkit.App;
import lab.appkit.AppDefinition;
import lab.appkit.GrowthProfile;

/** ABSTH_HEAP_BENIGN_14: Bounded TTL cache: 1 KiB values, 300 s expiry, cap 65536 entries; new entry every 8th request */
public final class HeapBenign14 {
    private HeapBenign14() { }

    public static void main(String[] args) {
        App.run(define());
    }

    public static AppDefinition define() {
        return AppDefinition.of("ABSTH_HEAP_BENIGN_14", "benign", "bounded_ttl_cache_2k")
                .description("Bounded TTL cache: 1 KiB values, 300 s expiry, cap 65536 entries; new entry every 8th request")
                .expected("Cache ramps to a steady TTL-bounded working set (~2.4 MiB) and plateaus")
                .expectedGrowthPattern("ramp_then_plateau")
                .expectedMemoryDomain("heap")
                .expectedDetection("TTL-bounded working set plateau under high load")
                .retentionMechanism("Entries expire after 300 s and are removed in step(); size capped at 65536 entries; insertion limited to every 8th request")
                .classificationRationale("The live set has an explicit upper bound, eviction, expiry, full release, or reuse path.")
                .leakTypes("")
                .combination("AbsthBaseChurn+AbsthHeapSafeMech.TtlCacheBenign")
                .param("churnKiB", 72)
                .param("serviceMs", 14.0)
                .param("valueBytes", 1024)
                .param("capItems", 65536)
                .param("ttlSec", 300)
                .param("insertEveryN", 8)
                .profile(GrowthProfile.constant())
                .load(64.0, 7.0)
                .seed(41014L)
                .mechanism(AbsthBaseChurn::new)
                .mechanism(AbsthHeapSafeMech.TtlCacheBenign::new)
                .build();
    }
}
