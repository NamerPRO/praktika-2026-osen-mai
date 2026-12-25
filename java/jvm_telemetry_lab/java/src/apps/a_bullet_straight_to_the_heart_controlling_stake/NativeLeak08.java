package apps.a_bullet_straight_to_the_heart_controlling_stake;

import lab.appkit.App;
import lab.appkit.AppDefinition;
import lab.appkit.GrowthProfile;

/** ABSTH_NATIVE_LEAK_08: Growing-chunk direct leak: starts at 1 MiB and adds 64 KiB per retained chunk every 60 s */
public final class NativeLeak08 {
    private NativeLeak08() { }

    public static void main(String[] args) {
        App.run(define());
    }

    public static AppDefinition define() {
        return AppDefinition.of("ABSTH_NATIVE_LEAK_08", "leak", "growing_chunk_direct_leak")
                .description("Growing-chunk direct leak: starts at 1 MiB and adds 64 KiB per retained chunk every 60 s")
                .expected("Direct memory grows with a convex trend to about 57 MiB; heap flat")
                .expectedGrowthPattern("accelerating")
                .expectedMemoryDomain("native")
                .expectedDetection("H_native: growing direct-memory increments")
                .retentionMechanism("Every 60 s a direct buffer is allocated and retained whose size grows by 64 KiB per step")
                .classificationRationale("Direct/mapped buffers are strongly retained and touched; Cleaner cannot free them.")
                .leakTypes("GrowingChunkLeak")
                .combination("AbsthBaseChurn+AbsthNativeMech.GrowingChunkLeak")
                .param("churnKiB", 20)
                .param("serviceMs", 0.0)
                .param("baseKiB", 1024)
                .param("growthKiBPerStep", 64)
                .param("periodSec", 60)
                .param("delaySec", 0)
                .param("maxSteps", 100)
                .profile(GrowthProfile.constant())
                .load(28.0, 4.0)
                .seed(46008L)
                .mechanism(AbsthBaseChurn::new)
                .mechanism(AbsthNativeMech.GrowingChunkLeak::new)
                .build();
    }
}
