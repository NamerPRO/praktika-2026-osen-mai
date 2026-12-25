package apps.a_bullet_straight_to_the_heart_controlling_stake;

import lab.appkit.App;
import lab.appkit.AppDefinition;
import lab.appkit.GrowthProfile;

/** ABSTH_HEAP_LEAK_12: Scheduler-driven large-array retention: one 256 KiB array every 10 s after 60 s delay */
public final class HeapLeak12 {
    private HeapLeak12() { }

    public static void main(String[] args) {
        App.run(define());
    }

    public static AppDefinition define() {
        return AppDefinition.of("ABSTH_HEAP_LEAK_12", "leak", "large_array_step_retention")
                .description("Scheduler-driven large-array retention: one 256 KiB array every 10 s after 60 s delay")
                .expected("Heap grows by about 44 MiB over 1800 s in 10 s steps; no OOM")
                .expectedGrowthPattern("linear")
                .expectedMemoryDomain("heap")
                .expectedDetection("Monotonic OldGen/heap growth from retained 256 KiB arrays")
                .retentionMechanism("Every 10 s a fresh 256 KiB byte[] is touched and added to a strong list")
                .classificationRationale("Application-owned strong references have no release path; OldGen grows over the window.")
                .leakTypes("LargeArrayStepLeak")
                .combination("AbsthBaseChurn+AbsthHeapMech.LargeArrayStepLeak")
                .param("churnKiB", 20)
                .param("serviceMs", 0.0)
                .param("unitKiB", 256)
                .param("periodSec", 10)
                .param("delaySec", 60)
                .param("maxSteps", 200)
                .profile(GrowthProfile.constant())
                .load(32.0, 4.0)
                .seed(42012L)
                .mechanism(AbsthBaseChurn::new)
                .mechanism(AbsthHeapMech.LargeArrayStepLeak::new)
                .build();
    }
}
