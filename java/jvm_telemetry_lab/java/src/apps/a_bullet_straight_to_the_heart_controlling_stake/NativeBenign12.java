package apps.a_bullet_straight_to_the_heart_controlling_stake;

import lab.appkit.App;
import lab.appkit.AppDefinition;
import lab.appkit.GrowthProfile;

/** ABSTH_NATIVE_BENIGN_12: Bounded ring of 4 mapped 8 MiB regions (32 MiB) rotating through 8 slots in a 64 MiB file every 300 s */
public final class NativeBenign12 {
    private NativeBenign12() { }

    public static void main(String[] args) {
        App.run(define());
    }

    public static AppDefinition define() {
        return AppDefinition.of("ABSTH_NATIVE_BENIGN_12", "benign", "mapped_bounded_ring")
                .description("Bounded ring of 4 mapped 8 MiB regions (32 MiB) rotating through 8 slots in a 64 MiB file every 300 s")
                .expected("Live mappings stay at 32 MiB (bounded), with periodic replacement of one region")
                .expectedGrowthPattern("plateau")
                .expectedMemoryDomain("native")
                .expectedDetection("H_native: bounded mapped ring, no sustained growth")
                .retentionMechanism("Exactly four mappings are held in a fixed array; each replacement drops one old mapping reference")
                .classificationRationale("Native memory has an explicit capacity/rotation/replace bound or is not retained at all.")
                .leakTypes("")
                .combination("AbsthBaseChurn+AbsthNativeMech.MappedRingBounded")
                .param("churnKiB", 72)
                .param("serviceMs", 15.0)
                .param("regions", 4)
                .param("regionMiB", 8)
                .param("slots", 8)
                .param("periodSec", 300)
                .profile(GrowthProfile.constant())
                .load(60.0, 7.0)
                .seed(45012L)
                .mechanism(AbsthBaseChurn::new)
                .mechanism(AbsthNativeMech.MappedRingBounded::new)
                .build();
    }
}
