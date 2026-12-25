package apps.a_bullet_straight_to_the_heart_controlling_stake;

import lab.appkit.App;
import lab.appkit.AppDefinition;
import lab.appkit.GrowthProfile;

/** ABSTH_NATIVE_LEAK_06: Delayed direct-buffer leak: flat for 300 s, then 3 MiB retained every 80 s */
public final class NativeLeak06 {
    private NativeLeak06() { }

    public static void main(String[] args) {
        App.run(define());
    }

    public static AppDefinition define() {
        return AppDefinition.of("ABSTH_NATIVE_LEAK_06", "leak", "delayed_native_direct_leak")
                .description("Delayed direct-buffer leak: flat for 300 s, then 3 MiB retained every 80 s")
                .expected("Direct memory is flat for 300 s then grows to about +57 MiB")
                .expectedGrowthPattern("delayed")
                .expectedMemoryDomain("native")
                .expectedDetection("H_native: delayed direct-memory growth")
                .retentionMechanism("After 300 s active time a 3 MiB touched direct buffer is retained every 80 s")
                .classificationRationale("Direct/mapped buffers are strongly retained and touched; Cleaner cannot free them.")
                .leakTypes("DelayedDirectStepLeak")
                .combination("AbsthBaseChurn+AbsthNativeMech.DirectStepLeak")
                .param("churnKiB", 22)
                .param("serviceMs", 0.0)
                .param("unitMiB", 3)
                .param("periodSec", 80)
                .param("delaySec", 300)
                .param("maxSteps", 100)
                .profile(GrowthProfile.constant())
                .load(26.0, 4.0)
                .seed(46006L)
                .mechanism(AbsthBaseChurn::new)
                .mechanism(AbsthNativeMech.DirectStepLeak::new)
                .build();
    }
}
