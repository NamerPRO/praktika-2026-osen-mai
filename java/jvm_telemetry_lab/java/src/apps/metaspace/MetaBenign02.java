package apps.metaspace;

import lab.appkit.App;
import lab.appkit.AppDefinition;
import lab.appkit.GrowthProfile;

/**
 * MS_BENIGN_02: ограниченный кэш загрузчиков — всего 64 загрузчика, в LRU
 * одновременно не более 16; после 16 с новые классы не создаются.
 */
public final class MetaBenign02 {
    public static void main(String[] args) {
        App.run(define());
    }

    public static AppDefinition define() {
        return AppDefinition.of("MS_BENIGN_02", "benign", "benign_bounded_cache")
                .description("Bounded ClassLoader cache: 64 loaders total, LRU capacity 16")
                .expected("Metaspace stays bounded below 1 MiB and stops growing after 16 s")
                .expectedGrowthPattern("ramp_then_plateau")
                .expectedMemoryDomain("metaspace")
                .expectedDetection("H_meta: bounded plateau; no unbounded loader retention")
                .retentionMechanism("LRU cache of 16 loaders with total cap 64; old loaders are released")
                .classificationRationale("bounded cache with eviction and hard cap")
                .leakTypes("")
                .combination("single:BoundedLoaderCache")
                .param("cacheCapacity", 16)
                .param("totalLoaders", 64)
                .param("loadersPerSec", 4)
                .param("churnKiB", 24)
                .profile(GrowthProfile.constant())
                .load(40.0, 4.0)
                .seed(7202L)
                .mechanism(MetaLeakMech.BoundedLoaderCache::new)
                .build();
    }
}
