package apps.a_bullet_straight_to_the_heart_controlling_stake;

import lab.appkit.App;
import lab.appkit.AppDefinition;
import lab.appkit.GrowthProfile;

/** ABSTH_NATIVE_LEAK_13: MappedByteBuffer leak: distinct 12 MiB file regions mapped and retained every 240 s (7 regions) */
public final class NativeLeak13 {
    private NativeLeak13() { }

    public static void main(String[] args) {
        App.run(define());
    }

    public static AppDefinition define() {
        return AppDefinition.of("ABSTH_NATIVE_LEAK_13", "leak", "slow_native_mapped_leak")
                .description("MappedByteBuffer leak: distinct 12 MiB file regions mapped and retained every 240 s (7 regions)")
                .expected("Mapped memory grows to about 84 MiB in 12 MiB steps; heap flat")
                .expectedGrowthPattern("stepwise")
                .expectedMemoryDomain("native")
                .expectedDetection("H_native: mapped buffer count/capacity grows; container mapped memory grows")
                .retentionMechanism("Each 240 s a new 12 MiB file region is mapped, touched and retained strongly (7 regions total)")
                .classificationRationale("Direct/mapped buffers are strongly retained and touched; Cleaner cannot free them.")
                .leakTypes("MappedStepLeak")
                .combination("AbsthBaseChurn+AbsthNativeMech.MappedStepLeak")
                .param("churnKiB", 20)
                .param("serviceMs", 0.0)
                .param("unitMiB", 12)
                .param("periodSec", 240)
                .param("delaySec", 0)
                .param("maxRegions", 7)
                .profile(GrowthProfile.constant())
                .load(28.0, 4.0)
                .seed(46013L)
                .mechanism(AbsthBaseChurn::new)
                .mechanism(AbsthNativeMech.MappedStepLeak::new)
                .build();
    }
}
