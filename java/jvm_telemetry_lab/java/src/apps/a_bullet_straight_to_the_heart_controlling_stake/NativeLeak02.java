package apps.a_bullet_straight_to_the_heart_controlling_stake;

import lab.appkit.App;
import lab.appkit.AppDefinition;
import lab.appkit.GrowthProfile;

/** ABSTH_NATIVE_LEAK_02: Slow direct-buffer leak: 1 MiB touched buffer retained every 30 s */
public final class NativeLeak02 {
    private NativeLeak02() { }

    public static void main(String[] args) {
        App.run(define());
    }

    public static AppDefinition define() {
        return AppDefinition.of("ABSTH_NATIVE_LEAK_02", "leak", "slow_native_direct_leak")
                .description("Slow direct-buffer leak: 1 MiB touched buffer retained every 30 s")
                .expected("Direct memory grows linearly to about 60 MiB; heap stays flat")
                .expectedGrowthPattern("linear")
                .expectedMemoryDomain("native")
                .expectedDetection("H_native: direct pool grows linearly")
                .retentionMechanism("Every 30 s a 1 MiB direct buffer is allocated, touched and retained")
                .classificationRationale("Direct/mapped buffers are strongly retained and touched; Cleaner cannot free them.")
                .leakTypes("DirectStepLeak")
                .combination("AbsthBaseChurn+AbsthNativeMech.DirectStepLeak")
                .param("churnKiB", 18)
                .param("serviceMs", 0.0)
                .param("unitMiB", 1)
                .param("periodSec", 30)
                .param("delaySec", 0)
                .param("maxSteps", 100)
                .profile(GrowthProfile.constant())
                .load(30.0, 4.0)
                .seed(46002L)
                .mechanism(AbsthBaseChurn::new)
                .mechanism(AbsthNativeMech.DirectStepLeak::new)
                .build();
    }
}
