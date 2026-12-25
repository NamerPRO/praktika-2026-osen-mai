package apps.a_bullet_straight_to_the_heart_controlling_stake;

import lab.appkit.App;
import lab.appkit.AppDefinition;
import lab.appkit.GrowthProfile;

/** ABSTH_NATIVE_LEAK_14: Delayed MappedByteBuffer leak: flat for 180 s, then 8 MiB regions every 240 s (7 regions) */
public final class NativeLeak14 {
    private NativeLeak14() { }

    public static void main(String[] args) {
        App.run(define());
    }

    public static AppDefinition define() {
        return AppDefinition.of("ABSTH_NATIVE_LEAK_14", "leak", "delayed_native_mapped_leak")
                .description("Delayed MappedByteBuffer leak: flat for 180 s, then 8 MiB regions every 240 s (7 regions)")
                .expected("Mapped memory is flat for 180 s then grows to about +56 MiB")
                .expectedGrowthPattern("delayed")
                .expectedMemoryDomain("native")
                .expectedDetection("H_native: delayed mapped-memory growth")
                .retentionMechanism("After 180 s active time an 8 MiB file region is mapped, touched and retained every 240 s")
                .classificationRationale("Direct/mapped buffers are strongly retained and touched; Cleaner cannot free them.")
                .leakTypes("DelayedMappedStepLeak")
                .combination("AbsthBaseChurn+AbsthNativeMech.MappedStepLeak")
                .param("churnKiB", 22)
                .param("serviceMs", 0.0)
                .param("unitMiB", 8)
                .param("periodSec", 240)
                .param("delaySec", 180)
                .param("maxRegions", 7)
                .profile(GrowthProfile.constant())
                .load(26.0, 4.0)
                .seed(46014L)
                .mechanism(AbsthBaseChurn::new)
                .mechanism(AbsthNativeMech.MappedStepLeak::new)
                .build();
    }
}
