package apps.a_bullet_straight_to_the_heart_controlling_stake;

import lab.appkit.App;
import lab.appkit.AppDefinition;
import lab.appkit.GrowthProfile;

/** ABSTH_NATIVE_LEAK_04: Slow direct-buffer leak: 4 MiB touched buffer retained every 90 s */
public final class NativeLeak04 {
    private NativeLeak04() { }

    public static void main(String[] args) {
        App.run(define());
    }

    public static AppDefinition define() {
        return AppDefinition.of("ABSTH_NATIVE_LEAK_04", "leak", "slow_native_direct_leak_4m")
                .description("Slow direct-buffer leak: 4 MiB touched buffer retained every 90 s")
                .expected("Direct memory grows linearly to about 80 MiB; heap stays flat")
                .expectedGrowthPattern("linear")
                .expectedMemoryDomain("native")
                .expectedDetection("H_native: direct pool grows in 4 MiB steps")
                .retentionMechanism("Every 90 s a 4 MiB direct buffer is allocated, touched and retained")
                .classificationRationale("Direct/mapped buffers are strongly retained and touched; Cleaner cannot free them.")
                .leakTypes("DirectStepLeak4MiB")
                .combination("AbsthBaseChurn+AbsthNativeMech.DirectStepLeak")
                .param("churnKiB", 16)
                .param("serviceMs", 0.0)
                .param("unitMiB", 4)
                .param("periodSec", 90)
                .param("delaySec", 0)
                .param("maxSteps", 100)
                .profile(GrowthProfile.constant())
                .load(32.0, 5.0)
                .seed(46004L)
                .mechanism(AbsthBaseChurn::new)
                .mechanism(AbsthNativeMech.DirectStepLeak::new)
                .build();
    }
}
