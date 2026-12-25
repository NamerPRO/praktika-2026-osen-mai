package apps.a_bullet_straight_to_the_heart_controlling_stake;

import lab.appkit.App;
import lab.appkit.AppDefinition;
import lab.appkit.GrowthProfile;

/** ABSTH_NATIVE_LEAK_01: Slow direct-buffer leak: 2 MiB touched buffer retained every 60 s */
public final class NativeLeak01 {
    private NativeLeak01() { }

    public static void main(String[] args) {
        App.run(define());
    }

    public static AppDefinition define() {
        return AppDefinition.of("ABSTH_NATIVE_LEAK_01", "leak", "slow_native_direct_leak")
                .description("Slow direct-buffer leak: 2 MiB touched buffer retained every 60 s")
                .expected("Direct memory grows linearly to about 60 MiB; heap stays flat")
                .expectedGrowthPattern("linear")
                .expectedMemoryDomain("native")
                .expectedDetection("H_native: DirectBufferStatistics/container direct grows; heap flat")
                .retentionMechanism("Every 60 s a 2 MiB direct buffer is allocated, touched and appended to a strong list")
                .classificationRationale("Direct/mapped buffers are strongly retained and touched; Cleaner cannot free them.")
                .leakTypes("DirectStepLeak")
                .combination("AbsthBaseChurn+AbsthNativeMech.DirectStepLeak")
                .param("churnKiB", 20)
                .param("serviceMs", 0.0)
                .param("unitMiB", 2)
                .param("periodSec", 60)
                .param("delaySec", 0)
                .param("maxSteps", 100)
                .profile(GrowthProfile.constant())
                .load(28.0, 4.0)
                .seed(46001L)
                .mechanism(AbsthBaseChurn::new)
                .mechanism(AbsthNativeMech.DirectStepLeak::new)
                .build();
    }
}
