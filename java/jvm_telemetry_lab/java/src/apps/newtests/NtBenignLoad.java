package apps.newtests;

import lab.appkit.App;
import lab.appkit.AppDefinition;
import lab.appkit.GrowthProfile;

/** NEWTESTS: temporary growth for 300 s, then release. */
public final class NtBenignLoad {
    public static void main(String[] args) {
        App.run(define());
    }

    public static AppDefinition define() {
        return AppDefinition.of("NT_BENIGN_LOAD", "benign", "benign_load_change")
                .description("Load transient: 16 KiB retained for 300 s, then released")
                .expected("rise then fall; tests load-explained growth")
                .expectedGrowthPattern("transient")
                .expectedMemoryDomain("heap")
                .expectedDetection("G1: should not be a persistent leak")
                .retentionMechanism("temporary bounded retention")
                .classificationRationale("load/transient look-alike")
                .leakTypes("")
                .combination("single:LoadStepTransient")
                .param("holdSec", 300)
                .param("valueBytes", 16384)
                .profile(GrowthProfile.constant())
                .load(40.0, 4.0)
                .seed(9103L)
                .mechanism(NewMech.LoadStepTransient::new)
                .build();
    }
}
