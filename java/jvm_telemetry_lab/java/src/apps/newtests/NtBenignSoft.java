package apps.newtests;

import lab.appkit.App;
import lab.appkit.AppDefinition;
import lab.appkit.GrowthProfile;

/** NEWTESTS: SoftReference cache; release under memory pressure. */
public final class NtBenignSoft {
    public static void main(String[] args) {
        App.run(define());
    }

    public static AppDefinition define() {
        return AppDefinition.of("NT_BENIGN_SOFT", "benign", "benign_reference")
                .description("SoftReference cache with release")
                .expected("temporary growth, then release; not a leak")
                .expectedGrowthPattern("fill_then_release")
                .expectedMemoryDomain("heap")
                .expectedDetection("G1: negative or plateau after release")
                .retentionMechanism("SoftReference cache")
                .classificationRationale("reference release look-alike")
                .leakTypes("")
                .combination("single:SoftRelease")
                .param("valueKiB", 32)
                .profile(GrowthProfile.constant())
                .load(50.0, 4.0)
                .seed(9102L)
                .mechanism(NewMech.SoftRelease::new)
                .build();
    }
}
