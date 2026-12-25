package apps.a_bullet_straight_to_the_heart_controlling_stake;

import lab.appkit.App;
import lab.appkit.AppDefinition;
import lab.appkit.GrowthProfile;

/** ABSTH_META_BENIGN_13: Combined bounded warm-up: 1800 hidden classes and 1200 loaders (cache 200) over 450 s */
public final class MetaBenign13 {
    private MetaBenign13() { }

    public static void main(String[] args) {
        App.run(define());
    }

    public static AppDefinition define() {
        return AppDefinition.of("ABSTH_META_BENIGN_13", "benign", "mixed_bounded_warmup_cache")
                .description("Combined bounded warm-up: 1800 hidden classes and 1200 loaders (cache 200) over 450 s")
                .expected("Metaspace ramps for 450 s to a bounded plateau; no class creation afterwards")
                .expectedGrowthPattern("ramp_then_plateau")
                .expectedMemoryDomain("metaspace")
                .expectedDetection("H_meta: bounded mixed warm-up plateau")
                .retentionMechanism("Fixed hidden-class budget and loader cache with capacity 200 and total cap 1200")
                .classificationRationale("Class metadata has an explicit warm-up budget, cache capacity, rotation bound, or no dynamic loading.")
                .leakTypes("")
                .combination("AbsthBaseChurn+AbsthMetaMech.MixedWarmupCache")
                .param("churnKiB", 72)
                .param("serviceMs", 15.0)
                .param("hiddenTotal", 1800)
                .param("hiddenWarmupSec", 450)
                .param("loaderTotal", 1200)
                .param("loaderWarmupSec", 450)
                .param("loaderCacheCapacity", 200)
                .profile(GrowthProfile.constant())
                .load(60.0, 8.0)
                .seed(43013L)
                .mechanism(AbsthBaseChurn::new)
                .mechanism(AbsthMetaMech.MixedWarmupCache::new)
                .build();
    }
}
