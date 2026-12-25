package apps.a_bullet_straight_to_the_heart_controlling_stake;

import lab.appkit.App;
import lab.appkit.AppDefinition;
import lab.appkit.GrowthProfile;

/** ABSTH_META_BENIGN_01: Bounded warm-up: 2500 hidden classes loaded over 600 s, then held in a bounded pool */
public final class MetaBenign01 {
    private MetaBenign01() { }

    public static void main(String[] args) {
        App.run(define());
    }

    public static AppDefinition define() {
        return AppDefinition.of("ABSTH_META_BENIGN_01", "benign", "bounded_hidden_warmup")
                .description("Bounded warm-up: 2500 hidden classes loaded over 600 s, then held in a bounded pool")
                .expected("Metaspace ramps by about 8 MiB over 600 s and then plateaus")
                .expectedGrowthPattern("ramp_then_plateau")
                .expectedMemoryDomain("metaspace")
                .expectedDetection("H_meta: bounded warm-up plateau, no class loading after 600 s")
                .retentionMechanism("Fixed 2500-class cap on retained hidden classes; creation stops after warmupSec")
                .classificationRationale("Class metadata has an explicit warm-up budget, cache capacity, rotation bound, or no dynamic loading.")
                .leakTypes("")
                .combination("AbsthBaseChurn+AbsthMetaMech.BoundedHiddenWarmup")
                .param("churnKiB", 64)
                .param("serviceMs", 15.0)
                .param("totalClasses", 2500)
                .param("warmupSec", 600)
                .param("template", "A")
                .profile(GrowthProfile.constant())
                .load(56.0, 7.0)
                .seed(43001L)
                .mechanism(AbsthBaseChurn::new)
                .mechanism(AbsthMetaMech.BoundedHiddenWarmup::new)
                .build();
    }
}
