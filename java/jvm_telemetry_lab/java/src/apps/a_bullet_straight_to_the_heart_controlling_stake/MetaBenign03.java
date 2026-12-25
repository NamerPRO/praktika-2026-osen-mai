package apps.a_bullet_straight_to_the_heart_controlling_stake;

import lab.appkit.App;
import lab.appkit.AppDefinition;
import lab.appkit.GrowthProfile;

/** ABSTH_META_BENIGN_03: Large bounded warm-up: 6000 hidden classes over 900 s, then flat */
public final class MetaBenign03 {
    private MetaBenign03() { }

    public static void main(String[] args) {
        App.run(define());
    }

    public static AppDefinition define() {
        return AppDefinition.of("ABSTH_META_BENIGN_03", "benign", "bounded_hidden_warmup_large")
                .description("Large bounded warm-up: 6000 hidden classes over 900 s, then flat")
                .expected("Metaspace ramps by about 19 MiB over 900 s and plateaus for the remaining 900 s")
                .expectedGrowthPattern("ramp_then_plateau")
                .expectedMemoryDomain("metaspace")
                .expectedDetection("H_meta: bounded warm-up plateau")
                .retentionMechanism("Hard 6000-class cap reached at 900 s; no further class creation")
                .classificationRationale("Class metadata has an explicit warm-up budget, cache capacity, rotation bound, or no dynamic loading.")
                .leakTypes("")
                .combination("AbsthBaseChurn+AbsthMetaMech.BoundedHiddenWarmup")
                .param("churnKiB", 56)
                .param("serviceMs", 15.0)
                .param("totalClasses", 6000)
                .param("warmupSec", 900)
                .param("template", "A")
                .profile(GrowthProfile.constant())
                .load(54.0, 7.0)
                .seed(43003L)
                .mechanism(AbsthBaseChurn::new)
                .mechanism(AbsthMetaMech.BoundedHiddenWarmup::new)
                .build();
    }
}
