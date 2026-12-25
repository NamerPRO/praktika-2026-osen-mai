package apps.a_bullet_straight_to_the_heart_controlling_stake;

import lab.appkit.App;
import lab.appkit.AppDefinition;
import lab.appkit.GrowthProfile;

/** ABSTH_HEAP_BENIGN_11: Bounded map keyed by cyclic ids: 12288 x 1 KiB values (12 MiB); a new value inserted every 8th request */
public final class HeapBenign11 {
    private HeapBenign11() { }

    public static void main(String[] args) {
        App.run(define());
    }

    public static AppDefinition define() {
        return AppDefinition.of("ABSTH_HEAP_BENIGN_11", "benign", "bounded_cyclic_key_map")
                .description("Bounded map keyed by cyclic ids: 12288 x 1 KiB values (12 MiB); a new value inserted every 8th request")
                .expected("Map fills to 12 MiB by ~1560 s and then replaces values in place without growth")
                .expectedGrowthPattern("ramp_then_plateau")
                .expectedMemoryDomain("heap")
                .expectedDetection("Bounded map plateau")
                .retentionMechanism("Fixed key cardinality and explicit size cap; each new value replaces an existing key; insertion rate limited to every 8th request")
                .classificationRationale("The live set has an explicit upper bound, eviction, expiry, full release, or reuse path.")
                .leakTypes("")
                .combination("AbsthBaseChurn+AbsthHeapSafeMech.BoundedCyclicMap")
                .param("churnKiB", 68)
                .param("serviceMs", 14.0)
                .param("capItems", 12288)
                .param("valueBytes", 1024)
                .param("insertEveryN", 8)
                .profile(GrowthProfile.constant())
                .load(63.0, 7.0)
                .seed(41011L)
                .mechanism(AbsthBaseChurn::new)
                .mechanism(AbsthHeapSafeMech.BoundedCyclicMap::new)
                .build();
    }
}
