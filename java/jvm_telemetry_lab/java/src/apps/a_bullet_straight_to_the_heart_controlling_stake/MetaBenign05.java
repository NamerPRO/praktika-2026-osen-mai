package apps.a_bullet_straight_to_the_heart_controlling_stake;

import lab.appkit.App;
import lab.appkit.AppDefinition;
import lab.appkit.GrowthProfile;

/** ABSTH_META_BENIGN_05: Bounded ClassLoader warm-up: 2000 loaders x 2 classes over 900 s, then plateau */
public final class MetaBenign05 {
    private MetaBenign05() { }

    public static void main(String[] args) {
        App.run(define());
    }

    public static AppDefinition define() {
        return AppDefinition.of("ABSTH_META_BENIGN_05", "benign", "bounded_loader_warmup_large")
                .description("Bounded ClassLoader warm-up: 2000 loaders x 2 classes over 900 s, then plateau")
                .expected("Metaspace ramps by about 13-16 MiB over 900 s then plateaus")
                .expectedGrowthPattern("ramp_then_plateau")
                .expectedMemoryDomain("metaspace")
                .expectedDetection("H_meta: bounded loader warm-up plateau")
                .retentionMechanism("Fixed total of 2000 child loaders; no class creation after 900 s")
                .classificationRationale("Class metadata has an explicit warm-up budget, cache capacity, rotation bound, or no dynamic loading.")
                .leakTypes("")
                .combination("AbsthBaseChurn+AbsthMetaMech.BoundedLoaderWarmup")
                .param("churnKiB", 60)
                .param("serviceMs", 15.0)
                .param("totalLoaders", 2000)
                .param("classesPerLoader", 2)
                .param("warmupSec", 900)
                .param("template", "AB")
                .profile(GrowthProfile.constant())
                .load(58.0, 7.0)
                .seed(43005L)
                .mechanism(AbsthBaseChurn::new)
                .mechanism(AbsthMetaMech.BoundedLoaderWarmup::new)
                .build();
    }
}
