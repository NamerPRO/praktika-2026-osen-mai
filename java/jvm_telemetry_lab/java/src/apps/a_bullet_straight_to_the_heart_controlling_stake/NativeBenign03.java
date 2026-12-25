package apps.a_bullet_straight_to_the_heart_controlling_stake;

import lab.appkit.App;
import lab.appkit.AppDefinition;
import lab.appkit.GrowthProfile;

/** ABSTH_NATIVE_BENIGN_03: Ramping reusable direct pool: 64 x 1 MiB added over 300 s, then reused with no growth */
public final class NativeBenign03 {
    private NativeBenign03() { }

    public static void main(String[] args) {
        App.run(define());
    }

    public static AppDefinition define() {
        return AppDefinition.of("ABSTH_NATIVE_BENIGN_03", "benign", "direct_pool_ramp_64m")
                .description("Ramping reusable direct pool: 64 x 1 MiB added over 300 s, then reused with no growth")
                .expected("Direct memory ramps to 64 MiB in 300 s and plateaus")
                .expectedGrowthPattern("ramp_then_plateau")
                .expectedMemoryDomain("native")
                .expectedDetection("H_native: bounded ramp then direct plateau")
                .retentionMechanism("Pool stops at 64 buffers; after 300 s buffers are only reused")
                .classificationRationale("Native memory has an explicit capacity/rotation/replace bound or is not retained at all.")
                .leakTypes("")
                .combination("AbsthBaseChurn+AbsthNativeMech.DirectPoolRamp")
                .param("churnKiB", 84)
                .param("serviceMs", 15.0)
                .param("targetCount", 64)
                .param("unitMiB", 1)
                .param("rampSec", 300)
                .profile(GrowthProfile.constant())
                .load(64.0, 8.0)
                .seed(45003L)
                .mechanism(AbsthBaseChurn::new)
                .mechanism(AbsthNativeMech.DirectPoolRamp::new)
                .build();
    }
}
