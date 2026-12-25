package apps.a_bullet_straight_to_the_heart_controlling_stake;

import lab.appkit.App;
import lab.appkit.AppDefinition;
import lab.appkit.GrowthProfile;

/** ABSTH_NATIVE_BENIGN_04: Direct-buffer churn: 16 KiB per request with no retention; Cleaner releases after GC */
public final class NativeBenign04 {
    private NativeBenign04() { }

    public static void main(String[] args) {
        App.run(define());
    }

    public static AppDefinition define() {
        return AppDefinition.of("ABSTH_NATIVE_BENIGN_04", "benign", "direct_churn_no_retention")
                .description("Direct-buffer churn: 16 KiB per request with no retention; Cleaner releases after GC")
                .expected("Direct memory oscillates at a low level and shows no sustained growth")
                .expectedGrowthPattern("constant")
                .expectedMemoryDomain("native")
                .expectedDetection("H_native: high direct allocation churn without trend")
                .retentionMechanism("Per-request direct buffers become unreachable immediately and are freed by Cleaner/GC")
                .classificationRationale("Native memory has an explicit capacity/rotation/replace bound or is not retained at all.")
                .leakTypes("")
                .combination("AbsthBaseChurn+AbsthNativeMech.DirectChurnBenign")
                .param("churnKiB", 64)
                .param("serviceMs", 15.0)
                .param("bufferKiB", 16)
                .profile(GrowthProfile.constant())
                .load(56.0, 7.0)
                .seed(45004L)
                .mechanism(AbsthBaseChurn::new)
                .mechanism(AbsthNativeMech.DirectChurnBenign::new)
                .build();
    }
}
