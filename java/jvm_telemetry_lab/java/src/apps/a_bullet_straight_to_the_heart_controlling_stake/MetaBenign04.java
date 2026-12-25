package apps.a_bullet_straight_to_the_heart_controlling_stake;

import lab.appkit.App;
import lab.appkit.AppDefinition;
import lab.appkit.GrowthProfile;

/** ABSTH_META_BENIGN_04: Bounded ClassLoader warm-up: 1200 loaders x 2 classes over 600 s, then plateau */
public final class MetaBenign04 {
    private MetaBenign04() { }

    public static void main(String[] args) {
        App.run(define());
    }

    public static AppDefinition define() {
        return AppDefinition.of("ABSTH_META_BENIGN_04", "benign", "bounded_loader_warmup")
                .description("Bounded ClassLoader warm-up: 1200 loaders x 2 classes over 600 s, then plateau")
                .expected("Metaspace ramps by about 8-10 MiB over 600 s and then plateaus")
                .expectedGrowthPattern("ramp_then_plateau")
                .expectedMemoryDomain("metaspace")
                .expectedDetection("H_meta: bounded loader warm-up plateau")
                .retentionMechanism("Fixed total of 1200 child loaders; creation stops at 600 s and all references are bounded")
                .classificationRationale("Class metadata has an explicit warm-up budget, cache capacity, rotation bound, or no dynamic loading.")
                .leakTypes("")
                .combination("AbsthBaseChurn+AbsthMetaMech.BoundedLoaderWarmup")
                .param("churnKiB", 64)
                .param("serviceMs", 15.0)
                .param("totalLoaders", 1200)
                .param("classesPerLoader", 2)
                .param("warmupSec", 600)
                .param("template", "AB")
                .profile(GrowthProfile.constant())
                .load(58.0, 7.0)
                .seed(43004L)
                .mechanism(AbsthBaseChurn::new)
                .mechanism(AbsthMetaMech.BoundedLoaderWarmup::new)
                .build();
    }
}
