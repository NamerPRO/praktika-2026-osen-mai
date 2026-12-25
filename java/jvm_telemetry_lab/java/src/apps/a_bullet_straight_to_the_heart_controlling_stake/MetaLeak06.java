package apps.a_bullet_straight_to_the_heart_controlling_stake;

import lab.appkit.App;
import lab.appkit.AppDefinition;
import lab.appkit.GrowthProfile;

/** ABSTH_META_LEAK_06: Slow hidden-class leak: 3 retained hidden classes/s (template A) */
public final class MetaLeak06 {
    private MetaLeak06() { }

    public static void main(String[] args) {
        App.run(define());
    }

    public static AppDefinition define() {
        return AppDefinition.of("ABSTH_META_LEAK_06", "leak", "slow_metaspace_hidden_leak")
                .description("Slow hidden-class leak: 3 retained hidden classes/s (template A)")
                .expected("Metaspace grows by about 18 MiB and loaded classes by ~5400 over 1800 s")
                .expectedGrowthPattern("linear")
                .expectedMemoryDomain("metaspace")
                .expectedDetection("H_meta: steady Metaspace growth from retained hidden Class objects")
                .retentionMechanism("defineHiddenClass creates unique classes; each Class object is appended to a strong list")
                .classificationRationale("Unbounded strong retention of ClassLoader/Class metadata; unload does not compensate.")
                .leakTypes("HiddenClassLeak")
                .combination("AbsthBaseChurn+AbsthMetaMech.HiddenLeak")
                .param("churnKiB", 20)
                .param("serviceMs", 0.0)
                .param("ratePerSec", 3.0)
                .param("template", "A")
                .param("delaySec", 0)
                .param("maxClasses", 12000)
                .profile(GrowthProfile.constant())
                .load(28.0, 4.0)
                .seed(44006L)
                .mechanism(AbsthBaseChurn::new)
                .mechanism(AbsthMetaMech.HiddenLeak::new)
                .build();
    }
}
