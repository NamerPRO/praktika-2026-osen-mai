package apps.a_bullet_straight_to_the_heart_controlling_stake;

import lab.appkit.App;
import lab.appkit.AppDefinition;
import lab.appkit.GrowthProfile;

/** ABSTH_NATIVE_LEAK_15: Mixed native leak: 384 B direct buffer per request + 1 MiB direct step/120 s + 8 MiB mapped region/270 s */
public final class NativeLeak15 {
    private NativeLeak15() { }

    public static void main(String[] args) {
        App.run(define());
    }

    public static AppDefinition define() {
        return AppDefinition.of("ABSTH_NATIVE_LEAK_15", "leak", "mixed_native_direct_mapped_leak")
                .description("Mixed native leak: 384 B direct buffer per request + 1 MiB direct step/120 s + 8 MiB mapped region/270 s")
                .expected("Direct+mapped memory grows to about +88 MiB over 1800 s")
                .expectedGrowthPattern("linear")
                .expectedMemoryDomain("native")
                .expectedDetection("H_native: combined per-request direct, stepped direct and mapped growth")
                .retentionMechanism("Per-request direct buffers, periodic 1 MiB direct steps and 8 MiB mapped regions are all strongly retained")
                .classificationRationale("Direct/mapped buffers are strongly retained and touched; Cleaner cannot free them.")
                .leakTypes("MixedNativeLeak")
                .combination("AbsthBaseChurn+AbsthNativeMech.MixedNativeLeak")
                .param("churnKiB", 24)
                .param("serviceMs", 0.0)
                .param("requestBytes", 384)
                .param("directStepMiB", 1)
                .param("directStepPeriodSec", 120)
                .param("mappedMiB", 8)
                .param("mappedPeriodSec", 270)
                .param("maxMappedRegions", 7)
                .profile(GrowthProfile.constant())
                .load(24.0, 4.0)
                .seed(46015L)
                .mechanism(AbsthBaseChurn::new)
                .mechanism(AbsthNativeMech.MixedNativeLeak::new)
                .build();
    }
}
