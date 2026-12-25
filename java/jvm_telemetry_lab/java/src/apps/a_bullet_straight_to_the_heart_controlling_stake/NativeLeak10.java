package apps.a_bullet_straight_to_the_heart_controlling_stake;

import lab.appkit.App;
import lab.appkit.AppDefinition;
import lab.appkit.GrowthProfile;

/** ABSTH_NATIVE_LEAK_10: Partial-release direct leak: 3 MiB every 60 s, every 6th dropped, 5/6 retained forever */
public final class NativeLeak10 {
    private NativeLeak10() { }

    public static void main(String[] args) {
        App.run(define());
    }

    public static AppDefinition define() {
        return AppDefinition.of("ABSTH_NATIVE_LEAK_10", "leak", "partial_release_direct_leak")
                .description("Partial-release direct leak: 3 MiB every 60 s, every 6th dropped, 5/6 retained forever")
                .expected("Direct memory grows linearly to about 75 MiB net despite periodic drops")
                .expectedGrowthPattern("linear")
                .expectedMemoryDomain("native")
                .expectedDetection("H_native: net direct-memory growth with 83% retention")
                .retentionMechanism("Every 60 s a 3 MiB buffer is allocated; every 6th is dropped and the other five are retained")
                .classificationRationale("Direct/mapped buffers are strongly retained and touched; Cleaner cannot free them.")
                .leakTypes("PartialReleaseDirectLeak")
                .combination("AbsthBaseChurn+AbsthNativeMech.PartialReleaseDirectLeak")
                .param("churnKiB", 18)
                .param("serviceMs", 0.0)
                .param("unitMiB", 3)
                .param("periodSec", 60)
                .param("freeEvery", 6)
                .param("maxSteps", 100)
                .profile(GrowthProfile.constant())
                .load(30.0, 5.0)
                .seed(46010L)
                .mechanism(AbsthBaseChurn::new)
                .mechanism(AbsthNativeMech.PartialReleaseDirectLeak::new)
                .build();
    }
}
