package apps.a_bullet_straight_to_the_heart_controlling_stake;

import lab.appkit.App;
import lab.appkit.AppDefinition;
import lab.appkit.GrowthProfile;

/** ABSTH_META_LEAK_07: Slow hidden-class leak: 2 retained hidden classes/s (template A) */
public final class MetaLeak07 {
    private MetaLeak07() { }

    public static void main(String[] args) {
        App.run(define());
    }

    public static AppDefinition define() {
        return AppDefinition.of("ABSTH_META_LEAK_07", "leak", "slow_metaspace_hidden_leak")
                .description("Slow hidden-class leak: 2 retained hidden classes/s (template A)")
                .expected("Metaspace grows by about 12 MiB and loaded classes by ~3600 over 1800 s")
                .expectedGrowthPattern("linear")
                .expectedMemoryDomain("metaspace")
                .expectedDetection("H_meta: steady Metaspace growth from retained hidden classes")
                .retentionMechanism("Two hidden classes per second are created and retained strongly")
                .classificationRationale("Unbounded strong retention of ClassLoader/Class metadata; unload does not compensate.")
                .leakTypes("HiddenClassLeak")
                .combination("AbsthBaseChurn+AbsthMetaMech.HiddenLeak")
                .param("churnKiB", 22)
                .param("serviceMs", 0.0)
                .param("ratePerSec", 2.0)
                .param("template", "A")
                .param("delaySec", 0)
                .param("maxClasses", 12000)
                .profile(GrowthProfile.constant())
                .load(26.0, 4.0)
                .seed(44007L)
                .mechanism(AbsthBaseChurn::new)
                .mechanism(AbsthMetaMech.HiddenLeak::new)
                .build();
    }
}
