package apps.a_bullet_straight_to_the_heart_controlling_stake;

import lab.appkit.App;
import lab.appkit.AppDefinition;
import lab.appkit.GrowthProfile;

/** ABSTH_META_BENIGN_15: Bounded warm-up with larger template B: 1500 hidden classes over 600 s, then plateau */
public final class MetaBenign15 {
    private MetaBenign15() { }

    public static void main(String[] args) {
        App.run(define());
    }

    public static AppDefinition define() {
        return AppDefinition.of("ABSTH_META_BENIGN_15", "benign", "bounded_hidden_warmup_large_template")
                .description("Bounded warm-up with larger template B: 1500 hidden classes over 600 s, then plateau")
                .expected("Metaspace ramps by about 8-12 MiB over 600 s and plateaus")
                .expectedGrowthPattern("ramp_then_plateau")
                .expectedMemoryDomain("metaspace")
                .expectedDetection("H_meta: bounded warm-up plateau with larger class metadata")
                .retentionMechanism("Fixed 1500-class cap using larger template B; creation stops after 600 s")
                .classificationRationale("Class metadata has an explicit warm-up budget, cache capacity, rotation bound, or no dynamic loading.")
                .leakTypes("")
                .combination("AbsthBaseChurn+AbsthMetaMech.BoundedHiddenWarmup")
                .param("churnKiB", 64)
                .param("serviceMs", 15.0)
                .param("totalClasses", 1500)
                .param("warmupSec", 600)
                .param("template", "B")
                .profile(GrowthProfile.constant())
                .load(56.0, 7.0)
                .seed(43015L)
                .mechanism(AbsthBaseChurn::new)
                .mechanism(AbsthMetaMech.BoundedHiddenWarmup::new)
                .build();
    }
}
