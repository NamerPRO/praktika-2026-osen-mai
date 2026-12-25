package apps.a_bullet_straight_to_the_heart_controlling_stake;

import lab.appkit.App;
import lab.appkit.AppDefinition;
import lab.appkit.GrowthProfile;

/** ABSTH_HEAP_LEAK_04: Leaky LRU-like cache: declared capacity 1024 is never enforced, payload 640 B retained per request */
public final class HeapLeak04 {
    private HeapLeak04() { }

    public static void main(String[] args) {
        App.run(define());
    }

    public static AppDefinition define() {
        return AppDefinition.of("ABSTH_HEAP_LEAK_04", "leak", "weakened_lru_cache_retention")
                .description("Leaky LRU-like cache: declared capacity 1024 is never enforced, payload 640 B retained per request")
                .expected("Heap/OldGen grow steadily by about 43 MiB over 1800 s; declared capacity is ignored")
                .expectedGrowthPattern("linear")
                .expectedMemoryDomain("heap")
                .expectedDetection("Positive OldGen growth despite nominal cache capacity")
                .retentionMechanism("A cache with a declared capacity lacks removeEldestEntry/explicit eviction, so entries accumulate")
                .classificationRationale("Application-owned strong references have no release path; OldGen grows over the window.")
                .leakTypes("BadLruCacheLeak")
                .combination("AbsthBaseChurn+AbsthHeapMech.BadLruCacheLeak")
                .param("churnKiB", 16)
                .param("serviceMs", 0.0)
                .param("payloadBytes", 640)
                .param("declaredCapacity", 1024)
                .profile(GrowthProfile.constant())
                .load(36.0, 5.0)
                .seed(42004L)
                .mechanism(AbsthBaseChurn::new)
                .mechanism(AbsthHeapMech.BadLruCacheLeak::new)
                .build();
    }
}
