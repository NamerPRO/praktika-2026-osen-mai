package apps.a_bullet_straight_to_the_heart_controlling_stake;

import lab.appkit.App;
import lab.appkit.AppDefinition;
import lab.appkit.GrowthProfile;

/** ABSTH_NATIVE_BENIGN_15: Reusable 64 MiB direct pool plus 12 KiB unreferenced direct churn per request and high heap churn */
public final class NativeBenign15 {
    private NativeBenign15() { }

    public static void main(String[] args) {
        App.run(define());
    }

    public static AppDefinition define() {
        return AppDefinition.of("ABSTH_NATIVE_BENIGN_15", "benign", "bounded_pool64_plus_heap_churn")
                .description("Reusable 64 MiB direct pool plus 12 KiB unreferenced direct churn per request and high heap churn")
                .expected("Direct memory flat around 64 MiB; heap remains bounded under high churn")
                .expectedGrowthPattern("constant")
                .expectedMemoryDomain("native")
                .expectedDetection("H_native: bounded pool plus non-retained churn, no growth trend")
                .retentionMechanism("Fixed 64-buffer direct pool reused; churn buffers are unreachable immediately")
                .classificationRationale("Native memory has an explicit capacity/rotation/replace bound or is not retained at all.")
                .leakTypes("")
                .combination("AbsthBaseChurn+AbsthNativeMech.DirectPoolReuse+AbsthNativeMech.DirectChurnBenign")
                .param("churnKiB", 84)
                .param("serviceMs", 15.0)
                .param("poolCount", 64)
                .param("unitMiB", 1)
                .param("bufferKiB", 12)
                .profile(GrowthProfile.constant())
                .load(62.0, 8.0)
                .seed(45015L)
                .mechanism(AbsthBaseChurn::new)
                .mechanism(AbsthNativeMech.DirectPoolReuse::new)
                .mechanism(AbsthNativeMech.DirectChurnBenign::new)
                .build();
    }
}
