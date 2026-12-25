package apps.a_bullet_straight_to_the_heart_controlling_stake;

import lab.appkit.App;
import lab.appkit.AppDefinition;
import lab.appkit.GrowthProfile;

/** ABSTH_META_LEAK_09: Hidden-class leak with larger template B: 2 retained hidden classes/s */
public final class MetaLeak09 {
    private MetaLeak09() { }

    public static void main(String[] args) {
        App.run(define());
    }

    public static AppDefinition define() {
        return AppDefinition.of("ABSTH_META_LEAK_09", "leak", "slow_metaspace_hidden_leak_large_template")
                .description("Hidden-class leak with larger template B: 2 retained hidden classes/s")
                .expected("Metaspace grows by about 20-29 MiB and loaded classes by ~3600 over 1800 s")
                .expectedGrowthPattern("linear")
                .expectedMemoryDomain("metaspace")
                .expectedDetection("H_meta: steady Metaspace growth with larger per-class metadata")
                .retentionMechanism("Two hidden classes/s from the larger template B are retained strongly")
                .classificationRationale("Unbounded strong retention of ClassLoader/Class metadata; unload does not compensate.")
                .leakTypes("HiddenClassLeakTemplateB")
                .combination("AbsthBaseChurn+AbsthMetaMech.HiddenLeak")
                .param("churnKiB", 20)
                .param("serviceMs", 0.0)
                .param("ratePerSec", 2.0)
                .param("template", "B")
                .param("delaySec", 0)
                .param("maxClasses", 12000)
                .profile(GrowthProfile.constant())
                .load(28.0, 5.0)
                .seed(44009L)
                .mechanism(AbsthBaseChurn::new)
                .mechanism(AbsthMetaMech.HiddenLeak::new)
                .build();
    }
}
