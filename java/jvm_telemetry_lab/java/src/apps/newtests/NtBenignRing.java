package apps.newtests;

import lab.appkit.App;
import lab.appkit.AppDefinition;
import lab.appkit.GrowthProfile;

/** NEWTESTS: bounded ring, allocation + eviction, stable live set. */
public final class NtBenignRing {
    public static void main(String[] args) {
        App.run(define());
    }

    public static AppDefinition define() {
        return AppDefinition.of("NT_BENIGN_RING", "benign", "benign_bounded_queue")
                .description("Bounded ring of 16 KiB buffers, max 12k entries")
                .expected("bounded sawtooth; stable live set")
                .expectedGrowthPattern("bounded")
                .expectedMemoryDomain("heap")
                .expectedDetection("G1: should not be a leak")
                .retentionMechanism("bounded ring")
                .classificationRationale("bounded queue look-alike")
                .leakTypes("")
                .combination("single:BoundedRing")
                .param("valueBytes", 16384)
                .param("maxEntries", 12000)
                .profile(GrowthProfile.constant())
                .load(50.0, 4.0)
                .seed(9104L)
                .mechanism(NewMech.BoundedRing::new)
                .build();
    }
}
