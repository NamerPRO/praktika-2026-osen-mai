package apps.a_bullet_straight_to_the_heart_controlling_stake;

import lab.appkit.App;
import lab.appkit.AppDefinition;
import lab.appkit.GrowthProfile;

/** ABSTH_NATIVE_LEAK_09: Partial-release direct leak: 2 MiB every 45 s, every 5th dropped, 80% retained forever */
public final class NativeLeak09 {
    private NativeLeak09() { }

    public static void main(String[] args) {
        App.run(define());
    }

    public static AppDefinition define() {
        return AppDefinition.of("ABSTH_NATIVE_LEAK_09", "leak", "partial_release_direct_leak")
                .description("Partial-release direct leak: 2 MiB every 45 s, every 5th dropped, 80% retained forever")
                .expected("Direct memory grows linearly to about 64 MiB net despite periodic drops")
                .expectedGrowthPattern("linear")
                .expectedMemoryDomain("native")
                .expectedDetection("H_native: net direct-memory growth with 80% retention")
                .retentionMechanism("Every 45 s a 2 MiB buffer is allocated; every 5th is dropped and the other four are retained")
                .classificationRationale("Direct/mapped buffers are strongly retained and touched; Cleaner cannot free them.")
                .leakTypes("PartialReleaseDirectLeak")
                .combination("AbsthBaseChurn+AbsthNativeMech.PartialReleaseDirectLeak")
                .param("churnKiB", 20)
                .param("serviceMs", 0.0)
                .param("unitMiB", 2)
                .param("periodSec", 45)
                .param("freeEvery", 5)
                .param("maxSteps", 100)
                .profile(GrowthProfile.constant())
                .load(28.0, 4.0)
                .seed(46009L)
                .mechanism(AbsthBaseChurn::new)
                .mechanism(AbsthNativeMech.PartialReleaseDirectLeak::new)
                .build();
    }
}
