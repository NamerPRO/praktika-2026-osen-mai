package apps.a_bullet_straight_to_the_heart_controlling_stake;

import lab.appkit.App;
import lab.appkit.AppDefinition;
import lab.appkit.GrowthProfile;

/** ABSTH_META_LEAK_13: Accelerating hidden-class leak: 2 classes/s base with 0.001 classes/s^2 acceleration */
public final class MetaLeak13 {
    private MetaLeak13() { }

    public static void main(String[] args) {
        App.run(define());
    }

    public static AppDefinition define() {
        return AppDefinition.of("ABSTH_META_LEAK_13", "leak", "accelerating_metaspace_hidden_leak")
                .description("Accelerating hidden-class leak: 2 classes/s base with 0.001 classes/s^2 acceleration")
                .expected("Metaspace grows with a mild convex trend to about +17 MiB and ~5200 classes")
                .expectedGrowthPattern("accelerating")
                .expectedMemoryDomain("metaspace")
                .expectedDetection("H_meta: accelerating Metaspace growth")
                .retentionMechanism("Hidden-class creation rate increases linearly with time; all classes retained")
                .classificationRationale("Unbounded strong retention of ClassLoader/Class metadata; unload does not compensate.")
                .leakTypes("AcceleratingHiddenClassLeak")
                .combination("AbsthBaseChurn+AbsthMetaMech.HiddenLeak")
                .param("churnKiB", 18)
                .param("serviceMs", 0.0)
                .param("ratePerSec", 2.0)
                .param("growthPerSec2", 0.001)
                .param("template", "A")
                .param("delaySec", 0)
                .param("maxClasses", 12000)
                .profile(GrowthProfile.constant())
                .load(30.0, 4.0)
                .seed(44013L)
                .mechanism(AbsthBaseChurn::new)
                .mechanism(AbsthMetaMech.HiddenLeak::new)
                .build();
    }
}
