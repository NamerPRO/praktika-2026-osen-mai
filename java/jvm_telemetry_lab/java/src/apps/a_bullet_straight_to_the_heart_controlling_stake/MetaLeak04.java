package apps.a_bullet_straight_to_the_heart_controlling_stake;

import lab.appkit.App;
import lab.appkit.AppDefinition;
import lab.appkit.GrowthProfile;

/** ABSTH_META_LEAK_04: Delayed ClassLoader leak: flat for 180 s, then 1.75 retained loaders/s defining A+B */
public final class MetaLeak04 {
    private MetaLeak04() { }

    public static void main(String[] args) {
        App.run(define());
    }

    public static AppDefinition define() {
        return AppDefinition.of("ABSTH_META_LEAK_04", "leak", "delayed_metaspace_classloader_leak")
                .description("Delayed ClassLoader leak: flat for 180 s, then 1.75 retained loaders/s defining A+B")
                .expected("Metaspace flat for 180 s then grows to about +25 MiB; loaded classes +~5670")
                .expectedGrowthPattern("delayed")
                .expectedMemoryDomain("metaspace")
                .expectedDetection("H_meta: delayed linear Metaspace growth")
                .retentionMechanism("After 180 s active time, retained child ClassLoaders define templates A and B at 1.75/s")
                .classificationRationale("Unbounded strong retention of ClassLoader/Class metadata; unload does not compensate.")
                .leakTypes("DelayedClassLoaderLeak")
                .combination("AbsthBaseChurn+AbsthMetaMech.ClassLoaderLeak")
                .param("churnKiB", 18)
                .param("serviceMs", 0.0)
                .param("ratePerSec", 1.75)
                .param("classesPerLoader", 2)
                .param("template", "AB")
                .param("delaySec", 180)
                .param("maxLoaders", 5000)
                .profile(GrowthProfile.constant())
                .load(32.0, 5.0)
                .seed(44004L)
                .mechanism(AbsthBaseChurn::new)
                .mechanism(AbsthMetaMech.ClassLoaderLeak::new)
                .build();
    }
}
