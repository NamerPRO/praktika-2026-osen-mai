package apps.a_bullet_straight_to_the_heart_controlling_stake;

import lab.appkit.App;
import lab.appkit.AppDefinition;
import lab.appkit.GrowthProfile;

/** ABSTH_META_BENIGN_07: Bounded loader cache: 4000 loaders at 8/s with FIFO capacity 500, then flat */
public final class MetaBenign07 {
    private MetaBenign07() { }

    public static void main(String[] args) {
        App.run(define());
    }

    public static AppDefinition define() {
        return AppDefinition.of("ABSTH_META_BENIGN_07", "benign", "bounded_loader_cache_large")
                .description("Bounded loader cache: 4000 loaders at 8/s with FIFO capacity 500, then flat")
                .expected("Metaspace stays bounded with 500 cached loaders; creation stops after 500 s")
                .expectedGrowthPattern("ramp_then_plateau")
                .expectedMemoryDomain("metaspace")
                .expectedDetection("H_meta: bounded cache plateau with eviction")
                .retentionMechanism("Cache capacity 500 with explicit eviction and hard cap 4000 created loaders")
                .classificationRationale("Class metadata has an explicit warm-up budget, cache capacity, rotation bound, or no dynamic loading.")
                .leakTypes("")
                .combination("AbsthBaseChurn+AbsthMetaMech.BoundedLoaderCache")
                .param("churnKiB", 80)
                .param("serviceMs", 15.0)
                .param("cacheCapacity", 500)
                .param("totalLoaders", 4000)
                .param("loadersPerSec", 8.0)
                .param("template", "A")
                .profile(GrowthProfile.constant())
                .load(64.0, 8.0)
                .seed(43007L)
                .mechanism(AbsthBaseChurn::new)
                .mechanism(AbsthMetaMech.BoundedLoaderCache::new)
                .build();
    }
}
