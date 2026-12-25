package apps.a_bullet_straight_to_the_heart_controlling_stake;

import lab.appkit.App;
import lab.appkit.AppDefinition;
import lab.appkit.GrowthProfile;

/** ABSTH_NATIVE_LEAK_05: Delayed direct-buffer leak: flat for 180 s, then 2 MiB retained every 50 s */
public final class NativeLeak05 {
    private NativeLeak05() { }

    public static void main(String[] args) {
        App.run(define());
    }

    public static AppDefinition define() {
        return AppDefinition.of("ABSTH_NATIVE_LEAK_05", "leak", "delayed_native_direct_leak")
                .description("Delayed direct-buffer leak: flat for 180 s, then 2 MiB retained every 50 s")
                .expected("Direct memory is flat for 180 s then grows to about +66 MiB")
                .expectedGrowthPattern("delayed")
                .expectedMemoryDomain("native")
                .expectedDetection("H_native: delayed direct-memory growth")
                .retentionMechanism("After 180 s active time a 2 MiB touched direct buffer is retained every 50 s")
                .classificationRationale("Direct/mapped buffers are strongly retained and touched; Cleaner cannot free them.")
                .leakTypes("DelayedDirectStepLeak")
                .combination("AbsthBaseChurn+AbsthNativeMech.DirectStepLeak")
                .param("churnKiB", 20)
                .param("serviceMs", 0.0)
                .param("unitMiB", 2)
                .param("periodSec", 50)
                .param("delaySec", 180)
                .param("maxSteps", 100)
                .profile(GrowthProfile.constant())
                .load(28.0, 4.0)
                .seed(46005L)
                .mechanism(AbsthBaseChurn::new)
                .mechanism(AbsthNativeMech.DirectStepLeak::new)
                .build();
    }
}
