package apps.a_bullet_straight_to_the_heart_controlling_stake;

import lab.appkit.App;
import lab.appkit.AppDefinition;
import lab.appkit.GrowthProfile;

/** ABSTH_NATIVE_LEAK_11: Bursty direct leak: 2 MiB retained every 20 s only during 180 s bursts every 600 s */
public final class NativeLeak11 {
    private NativeLeak11() { }

    public static void main(String[] args) {
        App.run(define());
    }

    public static AppDefinition define() {
        return AppDefinition.of("ABSTH_NATIVE_LEAK_11", "leak", "bursty_native_direct_leak")
                .description("Bursty direct leak: 2 MiB retained every 20 s only during 180 s bursts every 600 s")
                .expected("Direct memory grows in bursts with a net gain of about +54 MiB over 1800 s")
                .expectedGrowthPattern("bursty")
                .expectedMemoryDomain("native")
                .expectedDetection("H_native: bursty direct-memory growth with positive net trend")
                .retentionMechanism("During each burst every 20 s a 2 MiB touched direct buffer is retained; nothing is released")
                .classificationRationale("Direct/mapped buffers are strongly retained and touched; Cleaner cannot free them.")
                .leakTypes("BurstyDirectLeak")
                .combination("AbsthBaseChurn+AbsthNativeMech.BurstyDirectLeak")
                .param("churnKiB", 20)
                .param("serviceMs", 0.0)
                .param("burstPeriodSec", 600)
                .param("burstSec", 180)
                .param("allocPeriodSec", 20)
                .param("unitMiB", 2)
                .param("maxSteps", 100)
                .profile(GrowthProfile.constant())
                .load(28.0, 4.0)
                .seed(46011L)
                .mechanism(AbsthBaseChurn::new)
                .mechanism(AbsthNativeMech.BurstyDirectLeak::new)
                .build();
    }
}
