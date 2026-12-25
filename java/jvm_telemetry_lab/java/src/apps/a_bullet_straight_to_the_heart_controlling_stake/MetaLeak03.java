package apps.a_bullet_straight_to_the_heart_controlling_stake;

import lab.appkit.App;
import lab.appkit.AppDefinition;
import lab.appkit.GrowthProfile;

/** ABSTH_META_LEAK_03: Delayed ClassLoader leak: flat for 120 s, then 2 retained loaders/s defining A+B */
public final class MetaLeak03 {
    private MetaLeak03() { }

    public static void main(String[] args) {
        App.run(define());
    }

    public static AppDefinition define() {
        return AppDefinition.of("ABSTH_META_LEAK_03", "leak", "delayed_metaspace_classloader_leak")
                .description("Delayed ClassLoader leak: flat for 120 s, then 2 retained loaders/s defining A+B")
                .expected("Metaspace flat for 120 s then grows to about +29 MiB; loaded classes +~6700")
                .expectedGrowthPattern("delayed")
                .expectedMemoryDomain("metaspace")
                .expectedDetection("H_meta: flat segment followed by linear class metadata growth")
                .retentionMechanism("After 120 s active time, retained child ClassLoaders define templates A and B each second")
                .classificationRationale("Unbounded strong retention of ClassLoader/Class metadata; unload does not compensate.")
                .leakTypes("DelayedClassLoaderLeak")
                .combination("AbsthBaseChurn+AbsthMetaMech.ClassLoaderLeak")
                .param("churnKiB", 20)
                .param("serviceMs", 0.0)
                .param("ratePerSec", 2.0)
                .param("classesPerLoader", 2)
                .param("template", "AB")
                .param("delaySec", 120)
                .param("maxLoaders", 5000)
                .profile(GrowthProfile.constant())
                .load(30.0, 4.0)
                .seed(44003L)
                .mechanism(AbsthBaseChurn::new)
                .mechanism(AbsthMetaMech.ClassLoaderLeak::new)
                .build();
    }
}
