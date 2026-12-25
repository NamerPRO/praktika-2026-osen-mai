package apps.newtests;

import lab.appkit.App;
import lab.appkit.AppDefinition;
import lab.appkit.GrowthProfile;

/** NEWTESTS: net growth with periodic partial release (sawtooth). */
public final class NtLeakSawtooth {
    public static void main(String[] args) {
        App.run(define());
    }

    public static AppDefinition define() {
        return AppDefinition.of("NT_LEAK_SAWTOOTH", "leak", "heap_retention")
                .description("Sawtooth retention: grow and release 15% every 300 s")
                .expected("net positive growth with periodic drops")
                .expectedGrowthPattern("sawtooth_growth")
                .expectedMemoryDomain("heap")
                .expectedDetection("G1: tests robustness of the global slope to releases")
                .retentionMechanism("retain 4 KiB per request; drop 15% every 300 s")
                .classificationRationale("controlled sawtooth leak")
                .leakTypes("Sawtooth Retention")
                .combination("single:SawtoothRetention")
                .param("bytesPerRequest", 4096)
                .param("periodSec", 300)
                .param("releaseFrac", 0.15)
                .profile(GrowthProfile.constant())
                .load(30.0, 4.0)
                .seed(9003L)
                .mechanism(NewMech.SawtoothRetention::new)
                .build();
    }
}
