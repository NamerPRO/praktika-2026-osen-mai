package apps.newtests;

import lab.appkit.App;
import lab.appkit.AppDefinition;
import lab.appkit.GrowthProfile;

/** NEWTESTS: retention only during short bursts every 120 s. */
public final class NtLeakBursty {
    public static void main(String[] args) {
        App.run(define());
    }

    public static AppDefinition define() {
        return AppDefinition.of("NT_LEAK_BURSTY", "leak", "heap_retention")
                .description("Bursty retention: leak only during 20 s of every 120 s")
                .expected("intermittent growth; tests persistence versus plateau")
                .expectedGrowthPattern("bursty_growth")
                .expectedMemoryDomain("heap")
                .expectedDetection("G1: bursts may look like a plateau in some windows")
                .retentionMechanism("retain 8 KiB per request during bursts")
                .classificationRationale("controlled bursty leak")
                .leakTypes("Bursty Retention")
                .combination("single:BurstyRetention")
                .param("bytesPerRequest", 8192)
                .profile(GrowthProfile.constant())
                .load(40.0, 4.0)
                .seed(9004L)
                .mechanism(NewMech.BurstyRetention::new)
                .build();
    }
}
