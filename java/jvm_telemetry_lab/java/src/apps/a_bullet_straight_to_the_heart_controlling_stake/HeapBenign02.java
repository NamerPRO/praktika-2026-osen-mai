package apps.a_bullet_straight_to_the_heart_controlling_stake;

import lab.appkit.App;
import lab.appkit.AppDefinition;
import lab.appkit.GrowthProfile;

/** ABSTH_HEAP_BENIGN_02: Bounded LRU cache: 8192 x 1 KiB entries (8 MiB); a new entry is inserted every 8th request with LRU eviction */
public final class HeapBenign02 {
    private HeapBenign02() { }

    public static void main(String[] args) {
        App.run(define());
    }

    public static AppDefinition define() {
        return AppDefinition.of("ABSTH_HEAP_BENIGN_02", "benign", "bounded_lru_cache")
                .description("Bounded LRU cache: 8192 x 1 KiB entries (8 MiB); a new entry is inserted every 8th request with LRU eviction")
                .expected("Live cache ramps to about 8 MiB by ~960 s and then plateaus under continuous eviction; no sustained growth")
                .expectedGrowthPattern("plateau")
                .expectedMemoryDomain("heap")
                .expectedDetection("OldGen/heap plateau at bounded cache budget with high allocation churn")
                .retentionMechanism("Explicit 8 MiB cache bound; eldest entries are evicted on insertion once full; insertion rate limited to every 8th request")
                .classificationRationale("The live set has an explicit upper bound, eviction, expiry, full release, or reuse path.")
                .leakTypes("")
                .combination("AbsthBaseChurn+AbsthHeapSafeMech.BoundedLinkedCache")
                .param("churnKiB", 88)
                .param("serviceMs", 14.0)
                .param("valueBytes", 1024)
                .param("capacityItems", 8192)
                .param("insertEveryN", 8)
                .profile(GrowthProfile.constant())
                .load(68.0, 8.0)
                .seed(41002L)
                .mechanism(AbsthBaseChurn::new)
                .mechanism(AbsthHeapSafeMech.BoundedLinkedCache::new)
                .build();
    }
}
