package apps.a_bullet_straight_to_the_heart_controlling_stake;

import lab.appkit.App;
import lab.appkit.AppDefinition;
import lab.appkit.GrowthProfile;

/** ABSTH_META_BENIGN_06: Bounded loader cache: 3000 loaders created at 8/s with FIFO cache capacity 300, then flat */
public final class MetaBenign06 {
    private MetaBenign06() { }

    public static void main(String[] args) {
        App.run(define());
    }

    public static AppDefinition define() {
        return AppDefinition.of("ABSTH_META_BENIGN_06", "benign", "bounded_loader_cache")
                .description("Bounded loader cache: 3000 loaders created at 8/s with FIFO cache capacity 300, then flat")
                .expected("Metaspace stays bounded while 300 loaders are cached; creation stops after 375 s")
                .expectedGrowthPattern("ramp_then_plateau")
                .expectedMemoryDomain("metaspace")
                .expectedDetection("H_meta: bounded cache plateau with eviction")
                .retentionMechanism("FIFO cache evicts eldest loaders beyond capacity 300 and total created loaders is capped at 3000")
                .classificationRationale("Class metadata has an explicit warm-up budget, cache capacity, rotation bound, or no dynamic loading.")
                .leakTypes("")
                .combination("AbsthBaseChurn+AbsthMetaMech.BoundedLoaderCache")
                .param("churnKiB", 72)
                .param("serviceMs", 15.0)
                .param("cacheCapacity", 300)
                .param("totalLoaders", 3000)
                .param("loadersPerSec", 8.0)
                .param("template", "A")
                .profile(GrowthProfile.constant())
                .load(62.0, 8.0)
                .seed(43006L)
                .mechanism(AbsthBaseChurn::new)
                .mechanism(AbsthMetaMech.BoundedLoaderCache::new)
                .build();
    }
}
