package apps.a_bullet_straight_to_the_heart_controlling_stake;

import lab.appkit.App;
import lab.appkit.AppDefinition;
import lab.appkit.GrowthProfile;

/** ABSTH_META_BENIGN_14: Reusable proxy-like pool: 128 hidden classes created over 30 s, then reused */
public final class MetaBenign14 {
    private MetaBenign14() { }

    public static void main(String[] args) {
        App.run(define());
    }

    public static AppDefinition define() {
        return AppDefinition.of("ABSTH_META_BENIGN_14", "benign", "proxy_pool_reuse")
                .description("Reusable proxy-like pool: 128 hidden classes created over 30 s, then reused")
                .expected("Metaspace ramps by <1 MiB initially and remains flat")
                .expectedGrowthPattern("ramp_then_plateau")
                .expectedMemoryDomain("metaspace")
                .expectedDetection("H_meta: bounded pool plateau")
                .retentionMechanism("Fixed 128-class pool; class creation stops after 30 s")
                .classificationRationale("Class metadata has an explicit warm-up budget, cache capacity, rotation bound, or no dynamic loading.")
                .leakTypes("")
                .combination("AbsthBaseChurn+AbsthMetaMech.BoundedHiddenWarmup")
                .param("churnKiB", 96)
                .param("serviceMs", 15.0)
                .param("totalClasses", 128)
                .param("warmupSec", 30)
                .param("template", "A")
                .profile(GrowthProfile.constant())
                .load(64.0, 8.0)
                .seed(43014L)
                .mechanism(AbsthBaseChurn::new)
                .mechanism(AbsthMetaMech.BoundedHiddenWarmup::new)
                .build();
    }
}
