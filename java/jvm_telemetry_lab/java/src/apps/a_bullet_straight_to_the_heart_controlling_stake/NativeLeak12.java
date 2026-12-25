package apps.a_bullet_straight_to_the_heart_controlling_stake;

import lab.appkit.App;
import lab.appkit.AppDefinition;
import lab.appkit.GrowthProfile;

/** ABSTH_NATIVE_LEAK_12: Bounded-looking direct pool with declared capacity 24 x 2 MiB, but eviction is missing: all 40 buffers retained */
public final class NativeLeak12 {
    private NativeLeak12() { }

    public static void main(String[] args) {
        App.run(define());
    }

    public static AppDefinition define() {
        return AppDefinition.of("ABSTH_NATIVE_LEAK_12", "leak", "bounded_looking_direct_pool_leak")
                .description("Bounded-looking direct pool with declared capacity 24 x 2 MiB, but eviction is missing: all 40 buffers retained")
                .expected("Direct memory exceeds the declared 48 MiB cap and grows to about 80 MiB")
                .expectedGrowthPattern("linear")
                .expectedMemoryDomain("native")
                .expectedDetection("H_native: direct memory grows past nominal pool capacity")
                .retentionMechanism("Declared capacity is 24 buffers but the eviction branch is absent, so all 40 buffers remain reachable")
                .classificationRationale("Direct/mapped buffers are strongly retained and touched; Cleaner cannot free them.")
                .leakTypes("BoundedLookingPoolLeak")
                .combination("AbsthBaseChurn+AbsthNativeMech.BoundedLookingPoolLeak")
                .param("churnKiB", 20)
                .param("serviceMs", 0.0)
                .param("unitMiB", 2)
                .param("periodSec", 45)
                .param("declaredCapacityItems", 24)
                .param("maxSteps", 40)
                .profile(GrowthProfile.constant())
                .load(28.0, 4.0)
                .seed(46012L)
                .mechanism(AbsthBaseChurn::new)
                .mechanism(AbsthNativeMech.BoundedLookingPoolLeak::new)
                .build();
    }
}
