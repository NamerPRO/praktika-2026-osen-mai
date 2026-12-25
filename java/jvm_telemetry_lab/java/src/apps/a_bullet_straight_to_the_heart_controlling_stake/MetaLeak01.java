package apps.a_bullet_straight_to_the_heart_controlling_stake;

import lab.appkit.App;
import lab.appkit.AppDefinition;
import lab.appkit.GrowthProfile;

/** ABSTH_META_LEAK_01: Slow ClassLoader leak: 2 retained child loaders/s defining template A+B (4 classes/s) */
public final class MetaLeak01 {
    private MetaLeak01() { }

    public static void main(String[] args) {
        App.run(define());
    }

    public static AppDefinition define() {
        return AppDefinition.of("ABSTH_META_LEAK_01", "leak", "slow_metaspace_classloader_leak")
                .description("Slow ClassLoader leak: 2 retained child loaders/s defining template A+B (4 classes/s)")
                .expected("Metaspace grows by about 28-31 MiB and loaded classes by ~7200 over 1800 s")
                .expectedGrowthPattern("linear")
                .expectedMemoryDomain("metaspace")
                .expectedDetection("H_meta: steady Metaspace and loadedClassCount growth; classUnload does not compensate")
                .retentionMechanism("Each second two fresh child ClassLoaders define templates A and B; loaders and Class objects stay reachable")
                .classificationRationale("Unbounded strong retention of ClassLoader/Class metadata; unload does not compensate.")
                .leakTypes("ClassLoaderLeak")
                .combination("AbsthBaseChurn+AbsthMetaMech.ClassLoaderLeak")
                .param("churnKiB", 20)
                .param("serviceMs", 0.0)
                .param("ratePerSec", 2.0)
                .param("classesPerLoader", 2)
                .param("template", "AB")
                .param("delaySec", 0)
                .param("maxLoaders", 5000)
                .profile(GrowthProfile.constant())
                .load(28.0, 4.0)
                .seed(44001L)
                .mechanism(AbsthBaseChurn::new)
                .mechanism(AbsthMetaMech.ClassLoaderLeak::new)
                .build();
    }
}
