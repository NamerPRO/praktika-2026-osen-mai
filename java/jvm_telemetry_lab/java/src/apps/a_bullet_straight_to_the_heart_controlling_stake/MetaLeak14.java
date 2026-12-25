package apps.a_bullet_straight_to_the_heart_controlling_stake;

import lab.appkit.App;
import lab.appkit.AppDefinition;
import lab.appkit.GrowthProfile;

/** ABSTH_META_LEAK_14: Mixed metaspace leak: 2 hidden classes/s plus 1 retained loader/s defining A+B (4 classes/s) */
public final class MetaLeak14 {
    private MetaLeak14() { }

    public static void main(String[] args) {
        App.run(define());
    }

    public static AppDefinition define() {
        return AppDefinition.of("ABSTH_META_LEAK_14", "leak", "mixed_hidden_loader_metaspace_leak")
                .description("Mixed metaspace leak: 2 hidden classes/s plus 1 retained loader/s defining A+B (4 classes/s)")
                .expected("Metaspace grows by about +27 MiB and loaded classes by ~7200 over 1800 s")
                .expectedGrowthPattern("linear")
                .expectedMemoryDomain("metaspace")
                .expectedDetection("H_meta: steady Metaspace growth from mixed hidden and loader classes")
                .retentionMechanism("Hidden classes and retained child ClassLoaders defining A+B are both kept strongly")
                .classificationRationale("Unbounded strong retention of ClassLoader/Class metadata; unload does not compensate.")
                .leakTypes("MixedHiddenLoaderLeak")
                .combination("AbsthBaseChurn+AbsthMetaMech.MixedLeak")
                .param("churnKiB", 20)
                .param("serviceMs", 0.0)
                .param("hiddenRatePerSec", 2.0)
                .param("loadersPerSec", 1.0)
                .param("classesPerLoader", 2)
                .param("maxClasses", 12000)
                .profile(GrowthProfile.constant())
                .load(28.0, 4.0)
                .seed(44014L)
                .mechanism(AbsthBaseChurn::new)
                .mechanism(AbsthMetaMech.MixedLeak::new)
                .build();
    }
}
