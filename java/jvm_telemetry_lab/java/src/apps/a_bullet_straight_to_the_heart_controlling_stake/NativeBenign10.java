package apps.a_bullet_straight_to_the_heart_controlling_stake;

import lab.appkit.App;
import lab.appkit.AppDefinition;
import lab.appkit.GrowthProfile;

/** ABSTH_NATIVE_BENIGN_10: Reusable 40 MiB direct pool plus 8 KiB unreferenced direct churn per request and high heap churn */
public final class NativeBenign10 {
    private NativeBenign10() { }

    public static void main(String[] args) {
        App.run(define());
    }

    public static AppDefinition define() {
        return AppDefinition.of("ABSTH_NATIVE_BENIGN_10", "benign", "bounded_pool_plus_direct_churn")
                .description("Reusable 40 MiB direct pool plus 8 KiB unreferenced direct churn per request and high heap churn")
                .expected("Direct memory flat around 40 MiB with negligible short-lived churn")
                .expectedGrowthPattern("constant")
                .expectedMemoryDomain("native")
                .expectedDetection("H_native: bounded pool plus non-retained churn")
                .retentionMechanism("Pool is fixed and reused; per-request churn buffers are not retained")
                .classificationRationale("Native memory has an explicit capacity/rotation/replace bound or is not retained at all.")
                .leakTypes("")
                .combination("AbsthBaseChurn+AbsthNativeMech.DirectPoolReuse+AbsthNativeMech.DirectChurnBenign")
                .param("churnKiB", 68)
                .param("serviceMs", 15.0)
                .param("poolCount", 40)
                .param("unitMiB", 1)
                .param("bufferKiB", 8)
                .profile(GrowthProfile.constant())
                .load(58.0, 7.0)
                .seed(45010L)
                .mechanism(AbsthBaseChurn::new)
                .mechanism(AbsthNativeMech.DirectPoolReuse::new)
                .mechanism(AbsthNativeMech.DirectChurnBenign::new)
                .build();
    }
}
