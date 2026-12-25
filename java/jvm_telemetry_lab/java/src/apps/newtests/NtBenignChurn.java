package apps.newtests;

import lab.appkit.App;
import lab.appkit.AppDefinition;
import lab.appkit.GrowthProfile;

/** NEWTESTS: high allocation churn, no retained live set. */
public final class NtBenignChurn {
    public static void main(String[] args) {
        App.run(define());
    }

    public static AppDefinition define() {
        return AppDefinition.of("NT_BENIGN_CHURN", "benign", "benign_churn")
                .description("High transient allocation churn without retention")
                .expected("stable live set despite high allocation rate")
                .expectedGrowthPattern("flat")
                .expectedMemoryDomain("heap")
                .expectedDetection("G1: should remain flat")
                .retentionMechanism("transient buffers only")
                .classificationRationale("allocation churn look-alike")
                .leakTypes("")
                .combination("single:ChurnStable")
                .param("valueKiB", 256)
                .profile(GrowthProfile.constant())
                .load(30.0, 4.0)
                .seed(9105L)
                .mechanism(NewMech.ChurnStable::new)
                .build();
    }
}
