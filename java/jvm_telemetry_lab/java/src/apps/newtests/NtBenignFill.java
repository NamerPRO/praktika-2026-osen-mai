package apps.newtests;

import lab.appkit.App;
import lab.appkit.AppDefinition;
import lab.appkit.GrowthProfile;

/** NEWTESTS: bounded cache fills to 220 MiB, then flat. */
public final class NtBenignFill {
    public static void main(String[] args) {
        App.run(define());
    }

    public static AppDefinition define() {
        return AppDefinition.of("NT_BENIGN_FILL", "benign", "benign_bounded_cache")
                .description("Bounded fill: 220 MiB max, then flat")
                .expected("long fill followed by plateau")
                .expectedGrowthPattern("fill_then_flat")
                .expectedMemoryDomain("heap")
                .expectedDetection("G1: should not become a leak after plateau")
                .retentionMechanism("bounded byte cache")
                .classificationRationale("bounded cache look-alike")
                .leakTypes("")
                .combination("single:BoundedFill")
                .param("maxMiB", 220)
                .param("valueBytes", 4096)
                .profile(GrowthProfile.constant())
                .load(60.0, 4.0)
                .seed(9101L)
                .mechanism(NewMech.BoundedFill::new)
                .build();
    }
}
