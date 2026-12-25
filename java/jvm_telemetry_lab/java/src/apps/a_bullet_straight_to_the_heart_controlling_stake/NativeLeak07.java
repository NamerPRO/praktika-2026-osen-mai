package apps.a_bullet_straight_to_the_heart_controlling_stake;

import lab.appkit.App;
import lab.appkit.AppDefinition;
import lab.appkit.GrowthProfile;

/** ABSTH_NATIVE_LEAK_07: Growing-chunk direct leak: starts at 512 KiB and adds 64 KiB per retained chunk every 45 s */
public final class NativeLeak07 {
    private NativeLeak07() { }

    public static void main(String[] args) {
        App.run(define());
    }

    public static AppDefinition define() {
        return AppDefinition.of("ABSTH_NATIVE_LEAK_07", "leak", "growing_chunk_direct_leak")
                .description("Growing-chunk direct leak: starts at 512 KiB and adds 64 KiB per retained chunk every 45 s")
                .expected("Direct memory grows with an accelerating trend to about 69 MiB; heap flat")
                .expectedGrowthPattern("accelerating")
                .expectedMemoryDomain("native")
                .expectedDetection("H_native: growing direct-memory increments")
                .retentionMechanism("Every 45 s a direct buffer is allocated and retained whose size grows by 64 KiB per step")
                .classificationRationale("Direct/mapped buffers are strongly retained and touched; Cleaner cannot free them.")
                .leakTypes("GrowingChunkLeak")
                .combination("AbsthBaseChurn+AbsthNativeMech.GrowingChunkLeak")
                .param("churnKiB", 18)
                .param("serviceMs", 0.0)
                .param("baseKiB", 512)
                .param("growthKiBPerStep", 64)
                .param("periodSec", 45)
                .param("delaySec", 0)
                .param("maxSteps", 100)
                .profile(GrowthProfile.constant())
                .load(30.0, 4.0)
                .seed(46007L)
                .mechanism(AbsthBaseChurn::new)
                .mechanism(AbsthNativeMech.GrowingChunkLeak::new)
                .build();
    }
}
