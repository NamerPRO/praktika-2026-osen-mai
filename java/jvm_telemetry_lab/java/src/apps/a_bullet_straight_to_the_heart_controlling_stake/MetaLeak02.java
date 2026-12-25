package apps.a_bullet_straight_to_the_heart_controlling_stake;

import lab.appkit.App;
import lab.appkit.AppDefinition;
import lab.appkit.GrowthProfile;

/** ABSTH_META_LEAK_02: Slow ClassLoader leak: 1.5 retained child loaders/s defining A+B (3 classes/s) */
public final class MetaLeak02 {
    private MetaLeak02() { }

    public static void main(String[] args) {
        App.run(define());
    }

    public static AppDefinition define() {
        return AppDefinition.of("ABSTH_META_LEAK_02", "leak", "slow_metaspace_classloader_leak")
                .description("Slow ClassLoader leak: 1.5 retained child loaders/s defining A+B (3 classes/s)")
                .expected("Metaspace grows by about 21-24 MiB and loaded classes by ~5400 over 1800 s")
                .expectedGrowthPattern("linear")
                .expectedMemoryDomain("metaspace")
                .expectedDetection("H_meta: steady Metaspace and loadedClassCount growth")
                .retentionMechanism("Retained child ClassLoaders define templates A and B at 1.5 loaders/s")
                .classificationRationale("Unbounded strong retention of ClassLoader/Class metadata; unload does not compensate.")
                .leakTypes("ClassLoaderLeak")
                .combination("AbsthBaseChurn+AbsthMetaMech.ClassLoaderLeak")
                .param("churnKiB", 22)
                .param("serviceMs", 0.0)
                .param("ratePerSec", 1.5)
                .param("classesPerLoader", 2)
                .param("template", "AB")
                .param("delaySec", 0)
                .param("maxLoaders", 5000)
                .profile(GrowthProfile.constant())
                .load(26.0, 4.0)
                .seed(44002L)
                .mechanism(AbsthBaseChurn::new)
                .mechanism(AbsthMetaMech.ClassLoaderLeak::new)
                .build();
    }
}
