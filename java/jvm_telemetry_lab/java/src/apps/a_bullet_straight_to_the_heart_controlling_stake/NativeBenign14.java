package apps.a_bullet_straight_to_the_heart_controlling_stake;

import lab.appkit.App;
import lab.appkit.AppDefinition;
import lab.appkit.GrowthProfile;

/** ABSTH_NATIVE_BENIGN_14: Ramping reusable direct pool: 128 x 1 MiB added over 500 s, then reused */
public final class NativeBenign14 {
    private NativeBenign14() { }

    public static void main(String[] args) {
        App.run(define());
    }

    public static AppDefinition define() {
        return AppDefinition.of("ABSTH_NATIVE_BENIGN_14", "benign", "direct_pool_ramp_128m")
                .description("Ramping reusable direct pool: 128 x 1 MiB added over 500 s, then reused")
                .expected("Direct memory ramps to 128 MiB over 500 s and plateaus")
                .expectedGrowthPattern("ramp_then_plateau")
                .expectedMemoryDomain("native")
                .expectedDetection("H_native: bounded ramp then plateau at upper benign bound")
                .retentionMechanism("Pool capped at 128 buffers (128 MiB off-heap); after 500 s only reuse occurs")
                .classificationRationale("Native memory has an explicit capacity/rotation/replace bound or is not retained at all.")
                .leakTypes("")
                .combination("AbsthBaseChurn+AbsthNativeMech.DirectPoolRamp")
                .param("churnKiB", 68)
                .param("serviceMs", 15.0)
                .param("targetCount", 128)
                .param("unitMiB", 1)
                .param("rampSec", 500)
                .profile(GrowthProfile.constant())
                .load(58.0, 7.0)
                .seed(45014L)
                .mechanism(AbsthBaseChurn::new)
                .mechanism(AbsthNativeMech.DirectPoolRamp::new)
                .build();
    }
}
