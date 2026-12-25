package apps.a_bullet_straight_to_the_heart_controlling_stake;

import lab.appkit.App;
import lab.appkit.AppDefinition;
import lab.appkit.GrowthProfile;

/** ABSTH_HEAP_LEAK_08: Sawtooth heap leak: 1280 B/request retained, 18% of entries released every 300 s with positive net growth */
public final class HeapLeak08 {
    private HeapLeak08() { }

    public static void main(String[] args) {
        App.run(define());
    }

    public static AppDefinition define() {
        return AppDefinition.of("ABSTH_HEAP_LEAK_08", "leak", "sawtooth_partial_release_net_positive")
                .description("Sawtooth heap leak: 1280 B/request retained, 18% of entries released every 300 s with positive net growth")
                .expected("Heap rises with periodic partial drops and still gains about 38 MiB net over 1800 s")
                .expectedGrowthPattern("sawtooth")
                .expectedMemoryDomain("heap")
                .expectedDetection("Positive net OldGen growth with periodic partial release")
                .retentionMechanism("18% partial release every 300 s never compensates for the continuous 1280 B/request retention")
                .classificationRationale("Application-owned strong references have no release path; OldGen grows over the window.")
                .leakTypes("SawtoothPartialReleaseLeak")
                .combination("AbsthBaseChurn+AbsthHeapMech.SawtoothPartialReleaseLeak")
                .param("churnKiB", 20)
                .param("serviceMs", 0.0)
                .param("payloadBytes", 1280)
                .param("periodSec", 300)
                .param("releaseFrac", 0.18)
                .profile(GrowthProfile.constant())
                .load(32.0, 4.0)
                .seed(42008L)
                .mechanism(AbsthBaseChurn::new)
                .mechanism(AbsthHeapMech.SawtoothPartialReleaseLeak::new)
                .build();
    }
}
