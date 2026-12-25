package apps.a_bullet_straight_to_the_heart_controlling_stake;

import lab.appkit.App;
import lab.appkit.AppDefinition;
import lab.appkit.GrowthProfile;

/** ABSTH_NATIVE_BENIGN_08: Ramping reusable direct pool: 72 x 1 MiB added over 360 s, then reused */
public final class NativeBenign08 {
    private NativeBenign08() { }

    public static void main(String[] args) {
        App.run(define());
    }

    public static AppDefinition define() {
        return AppDefinition.of("ABSTH_NATIVE_BENIGN_08", "benign", "direct_pool_ramp_72m")
                .description("Ramping reusable direct pool: 72 x 1 MiB added over 360 s, then reused")
                .expected("Direct memory ramps to 72 MiB over 360 s and plateaus")
                .expectedGrowthPattern("ramp_then_plateau")
                .expectedMemoryDomain("native")
                .expectedDetection("H_native: bounded ramp then plateau")
                .retentionMechanism("Pool capped at 72 buffers; after 360 s only reuse occurs")
                .classificationRationale("Native memory has an explicit capacity/rotation/replace bound or is not retained at all.")
                .leakTypes("")
                .combination("AbsthBaseChurn+AbsthNativeMech.DirectPoolRamp")
                .param("churnKiB", 80)
                .param("serviceMs", 15.0)
                .param("targetCount", 72)
                .param("unitMiB", 1)
                .param("rampSec", 360)
                .profile(GrowthProfile.constant())
                .load(62.0, 8.0)
                .seed(45008L)
                .mechanism(AbsthBaseChurn::new)
                .mechanism(AbsthNativeMech.DirectPoolRamp::new)
                .build();
    }
}
