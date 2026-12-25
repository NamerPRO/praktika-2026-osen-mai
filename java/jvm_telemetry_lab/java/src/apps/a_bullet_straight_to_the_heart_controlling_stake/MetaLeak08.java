package apps.a_bullet_straight_to_the_heart_controlling_stake;

import lab.appkit.App;
import lab.appkit.AppDefinition;
import lab.appkit.GrowthProfile;

/** ABSTH_META_LEAK_08: Slow hidden-class leak: 4 retained hidden classes/s (template A) */
public final class MetaLeak08 {
    private MetaLeak08() { }

    public static void main(String[] args) {
        App.run(define());
    }

    public static AppDefinition define() {
        return AppDefinition.of("ABSTH_META_LEAK_08", "leak", "slow_metaspace_hidden_leak")
                .description("Slow hidden-class leak: 4 retained hidden classes/s (template A)")
                .expected("Metaspace grows by about 24 MiB and loaded classes by ~7200 over 1800 s")
                .expectedGrowthPattern("linear")
                .expectedMemoryDomain("metaspace")
                .expectedDetection("H_meta: steady Metaspace growth from retained hidden classes")
                .retentionMechanism("Four hidden classes per second are created and retained strongly")
                .classificationRationale("Unbounded strong retention of ClassLoader/Class metadata; unload does not compensate.")
                .leakTypes("HiddenClassLeak")
                .combination("AbsthBaseChurn+AbsthMetaMech.HiddenLeak")
                .param("churnKiB", 18)
                .param("serviceMs", 0.0)
                .param("ratePerSec", 4.0)
                .param("template", "A")
                .param("delaySec", 0)
                .param("maxClasses", 12000)
                .profile(GrowthProfile.constant())
                .load(30.0, 4.0)
                .seed(44008L)
                .mechanism(AbsthBaseChurn::new)
                .mechanism(AbsthMetaMech.HiddenLeak::new)
                .build();
    }
}
