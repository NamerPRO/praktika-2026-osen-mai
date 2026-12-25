package apps.a_bullet_straight_to_the_heart_controlling_stake;

import lab.appkit.App;
import lab.appkit.AppDefinition;
import lab.appkit.GrowthProfile;

/** ABSTH_HEAP_LEAK_09: Bursty heap leak: retains 1280 B per request only during 120 s bursts every 300 s */
public final class HeapLeak09 {
    private HeapLeak09() { }

    public static void main(String[] args) {
        App.run(define());
    }

    public static AppDefinition define() {
        return AppDefinition.of("ABSTH_HEAP_LEAK_09", "leak", "bursty_heap_retention")
                .description("Bursty heap leak: retains 1280 B per request only during 120 s bursts every 300 s")
                .expected("Heap grows in bursts with a net gain of about 33 MiB over 1800 s")
                .expectedGrowthPattern("bursty")
                .expectedMemoryDomain("heap")
                .expectedDetection("Bursty positive OldGen growth with positive net trend")
                .retentionMechanism("All payloads retained during active bursts remain reachable; there is no release between bursts")
                .classificationRationale("Application-owned strong references have no release path; OldGen grows over the window.")
                .leakTypes("BurstyRetentionLeak")
                .combination("AbsthBaseChurn+AbsthHeapMech.BurstyRetentionLeak")
                .param("churnKiB", 16)
                .param("serviceMs", 0.0)
                .param("payloadBytes", 1280)
                .param("burstSec", 120)
                .param("burstPeriodSec", 300)
                .profile(GrowthProfile.constant())
                .load(36.0, 5.0)
                .seed(42009L)
                .mechanism(AbsthBaseChurn::new)
                .mechanism(AbsthHeapMech.BurstyRetentionLeak::new)
                .build();
    }
}
