package apps.a_bullet_straight_to_the_heart_controlling_stake;

import lab.appkit.App;
import lab.appkit.AppDefinition;
import lab.appkit.GrowthProfile;

/** ABSTH_META_BENIGN_12: Bursty bounded warm-up: 6 bursts of 350 hidden classes over 720 s, then flat */
public final class MetaBenign12 {
    private MetaBenign12() { }

    public static void main(String[] args) {
        App.run(define());
    }

    public static AppDefinition define() {
        return AppDefinition.of("ABSTH_META_BENIGN_12", "benign", "bounded_bursty_warmup")
                .description("Bursty bounded warm-up: 6 bursts of 350 hidden classes over 720 s, then flat")
                .expected("Metaspace ramps in 6 bounded bursts to about 7 MiB and then plateaus")
                .expectedGrowthPattern("ramp_then_plateau")
                .expectedMemoryDomain("metaspace")
                .expectedDetection("H_meta: stepped bounded warm-up plateau")
                .retentionMechanism("Fixed total of 2100 hidden classes created in six bounded bursts; no classes after 720 s")
                .classificationRationale("Class metadata has an explicit warm-up budget, cache capacity, rotation bound, or no dynamic loading.")
                .leakTypes("")
                .combination("AbsthBaseChurn+AbsthMetaMech.BoundedWarmupBursty")
                .param("churnKiB", 64)
                .param("serviceMs", 15.0)
                .param("bursts", 6)
                .param("burstSize", 350)
                .param("burstEverySec", 120)
                .param("burstSpreadSec", 10)
                .param("template", "A")
                .profile(GrowthProfile.constant())
                .load(56.0, 7.0)
                .seed(43012L)
                .mechanism(AbsthBaseChurn::new)
                .mechanism(AbsthMetaMech.BoundedWarmupBursty::new)
                .build();
    }
}
