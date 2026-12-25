package apps.a_bullet_straight_to_the_heart_controlling_stake;

import lab.appkit.App;
import lab.appkit.AppDefinition;
import lab.appkit.GrowthProfile;

/** ABSTH_META_BENIGN_02: Bounded warm-up: 4000 hidden classes loaded over 800 s, then plateau */
public final class MetaBenign02 {
    private MetaBenign02() { }

    public static void main(String[] args) {
        App.run(define());
    }

    public static AppDefinition define() {
        return AppDefinition.of("ABSTH_META_BENIGN_02", "benign", "bounded_hidden_warmup")
                .description("Bounded warm-up: 4000 hidden classes loaded over 800 s, then plateau")
                .expected("Metaspace ramps by about 13 MiB over 800 s and then plateaus")
                .expectedGrowthPattern("ramp_then_plateau")
                .expectedMemoryDomain("metaspace")
                .expectedDetection("H_meta: bounded warm-up plateau")
                .retentionMechanism("Fixed 4000-class cap; hidden classes are loaded only during the first 800 s")
                .classificationRationale("Class metadata has an explicit warm-up budget, cache capacity, rotation bound, or no dynamic loading.")
                .leakTypes("")
                .combination("AbsthBaseChurn+AbsthMetaMech.BoundedHiddenWarmup")
                .param("churnKiB", 72)
                .param("serviceMs", 15.0)
                .param("totalClasses", 4000)
                .param("warmupSec", 800)
                .param("template", "A")
                .profile(GrowthProfile.constant())
                .load(60.0, 7.0)
                .seed(43002L)
                .mechanism(AbsthBaseChurn::new)
                .mechanism(AbsthMetaMech.BoundedHiddenWarmup::new)
                .build();
    }
}
