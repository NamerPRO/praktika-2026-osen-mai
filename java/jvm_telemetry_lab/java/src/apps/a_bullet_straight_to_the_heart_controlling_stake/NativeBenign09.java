package apps.a_bullet_straight_to_the_heart_controlling_stake;

import lab.appkit.App;
import lab.appkit.AppDefinition;
import lab.appkit.GrowthProfile;

/** ABSTH_NATIVE_BENIGN_09: Bursty direct allocation: one 1 MiB buffer every 10 s during 120 s bursts every 600 s, fully released after each burst */
public final class NativeBenign09 {
    private NativeBenign09() { }

    public static void main(String[] args) {
        App.run(define());
    }

    public static AppDefinition define() {
        return AppDefinition.of("ABSTH_NATIVE_BENIGN_09", "benign", "burst_direct_release_cycles")
                .description("Bursty direct allocation: one 1 MiB buffer every 10 s during 120 s bursts every 600 s, fully released after each burst")
                .expected("Direct memory oscillates up to 12 MiB and returns to baseline between bursts")
                .expectedGrowthPattern("sawtooth")
                .expectedMemoryDomain("native")
                .expectedDetection("H_native: bounded sawtooth with full release")
                .retentionMechanism("All buffers allocated in a burst are dropped at burst end; Cleaner releases them after GC")
                .classificationRationale("Native memory has an explicit capacity/rotation/replace bound or is not retained at all.")
                .leakTypes("")
                .combination("AbsthBaseChurn+AbsthNativeMech.BurstDirectCycles")
                .param("churnKiB", 64)
                .param("serviceMs", 15.0)
                .param("burstPeriodSec", 600)
                .param("burstSec", 120)
                .param("allocEverySec", 10)
                .param("unitMiB", 1)
                .profile(GrowthProfile.constant())
                .load(56.0, 7.0)
                .seed(45009L)
                .mechanism(AbsthBaseChurn::new)
                .mechanism(AbsthNativeMech.BurstDirectCycles::new)
                .build();
    }
}
