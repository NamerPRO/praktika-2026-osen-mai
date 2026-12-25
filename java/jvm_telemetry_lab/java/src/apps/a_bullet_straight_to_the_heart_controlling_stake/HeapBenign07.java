package apps.a_bullet_straight_to_the_heart_controlling_stake;

import lab.appkit.App;
import lab.appkit.AppDefinition;
import lab.appkit.GrowthProfile;

/** ABSTH_HEAP_BENIGN_07: Bounded TTL cache: 1 KiB values, max 65536 entries (64 MiB), 600 s expiry; new entry every 8th request */
public final class HeapBenign07 {
    private HeapBenign07() { }

    public static void main(String[] args) {
        App.run(define());
    }

    public static AppDefinition define() {
        return AppDefinition.of("ABSTH_HEAP_BENIGN_07", "benign", "bounded_ttl_cache")
                .description("Bounded TTL cache: 1 KiB values, max 65536 entries (64 MiB), 600 s expiry; new entry every 8th request")
                .expected("Cache ramps to a steady TTL-bounded live set (~5 MiB) and plateaus")
                .expectedGrowthPattern("ramp_then_plateau")
                .expectedMemoryDomain("heap")
                .expectedDetection("Bounded TTL cache plateau with high load")
                .retentionMechanism("Entries expire after 600 s and are removed in step(); insertion-order cap bounds the cache; insertion limited to every 8th request")
                .classificationRationale("The live set has an explicit upper bound, eviction, expiry, full release, or reuse path.")
                .leakTypes("")
                .combination("AbsthBaseChurn+AbsthHeapSafeMech.TtlCacheBenign")
                .param("churnKiB", 88)
                .param("serviceMs", 14.0)
                .param("valueBytes", 1024)
                .param("capItems", 65536)
                .param("ttlSec", 600)
                .param("insertEveryN", 8)
                .profile(GrowthProfile.constant())
                .load(68.0, 8.0)
                .seed(41007L)
                .mechanism(AbsthBaseChurn::new)
                .mechanism(AbsthHeapSafeMech.TtlCacheBenign::new)
                .build();
    }
}
