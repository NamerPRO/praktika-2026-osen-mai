package apps.a_bullet_straight_to_the_heart_controlling_stake;

import lab.appkit.App;
import lab.appkit.AppDefinition;
import lab.appkit.GrowthProfile;

/** ABSTH_META_LEAK_10: Delayed hidden-class leak: flat for 180 s, then 4 retained hidden classes/s */
public final class MetaLeak10 {
    private MetaLeak10() { }

    public static void main(String[] args) {
        App.run(define());
    }

    public static AppDefinition define() {
        return AppDefinition.of("ABSTH_META_LEAK_10", "leak", "delayed_metaspace_hidden_leak")
                .description("Delayed hidden-class leak: flat for 180 s, then 4 retained hidden classes/s")
                .expected("Metaspace flat for 180 s then grows by about +21 MiB; loaded classes +~6480")
                .expectedGrowthPattern("delayed")
                .expectedMemoryDomain("metaspace")
                .expectedDetection("H_meta: flat segment followed by linear Metaspace growth")
                .retentionMechanism("After 180 s active time, four hidden classes per second are retained")
                .classificationRationale("Unbounded strong retention of ClassLoader/Class metadata; unload does not compensate.")
                .leakTypes("DelayedHiddenClassLeak")
                .combination("AbsthBaseChurn+AbsthMetaMech.HiddenLeak")
                .param("churnKiB", 20)
                .param("serviceMs", 0.0)
                .param("ratePerSec", 4.0)
                .param("template", "A")
                .param("delaySec", 180)
                .param("maxClasses", 12000)
                .profile(GrowthProfile.constant())
                .load(30.0, 4.0)
                .seed(44010L)
                .mechanism(AbsthBaseChurn::new)
                .mechanism(AbsthMetaMech.HiddenLeak::new)
                .build();
    }
}
