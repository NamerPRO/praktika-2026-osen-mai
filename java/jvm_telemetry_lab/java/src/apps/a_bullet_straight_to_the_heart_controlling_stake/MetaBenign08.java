package apps.a_bullet_straight_to_the_heart_controlling_stake;

import lab.appkit.App;
import lab.appkit.AppDefinition;
import lab.appkit.GrowthProfile;

/** ABSTH_META_BENIGN_08: Reusable pool of 96 hidden classes warmed up in 20 s and reused thereafter */
public final class MetaBenign08 {
    private MetaBenign08() { }

    public static void main(String[] args) {
        App.run(define());
    }

    public static AppDefinition define() {
        return AppDefinition.of("ABSTH_META_BENIGN_08", "benign", "reuse_pool_hidden_classes")
                .description("Reusable pool of 96 hidden classes warmed up in 20 s and reused thereafter")
                .expected("Metaspace shows a tiny initial ramp (<1 MiB) and stays flat")
                .expectedGrowthPattern("ramp_then_plateau")
                .expectedMemoryDomain("metaspace")
                .expectedDetection("H_meta: flat after bounded pool warm-up")
                .retentionMechanism("Fixed pool of 96 hidden classes created once and retained; no further class creation")
                .classificationRationale("Class metadata has an explicit warm-up budget, cache capacity, rotation bound, or no dynamic loading.")
                .leakTypes("")
                .combination("AbsthBaseChurn+AbsthMetaMech.BoundedHiddenWarmup")
                .param("churnKiB", 88)
                .param("serviceMs", 15.0)
                .param("totalClasses", 96)
                .param("warmupSec", 20)
                .param("template", "A")
                .profile(GrowthProfile.constant())
                .load(64.0, 8.0)
                .seed(43008L)
                .mechanism(AbsthBaseChurn::new)
                .mechanism(AbsthMetaMech.BoundedHiddenWarmup::new)
                .build();
    }
}
