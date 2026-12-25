package apps.a_bullet_straight_to_the_heart_controlling_stake;

import lab.appkit.App;
import lab.appkit.AppDefinition;
import lab.appkit.GrowthProfile;

/** ABSTH_NATIVE_BENIGN_13: Ramping reusable direct pool: 80 x 1 MiB added over 400 s, then reused */
public final class NativeBenign13 {
    private NativeBenign13() { }

    public static void main(String[] args) {
        App.run(define());
    }

    public static AppDefinition define() {
        return AppDefinition.of("ABSTH_NATIVE_BENIGN_13", "benign", "direct_pool_ramp_80m")
                .description("Ramping reusable direct pool: 80 x 1 MiB added over 400 s, then reused")
                .expected("Direct memory ramps to 80 MiB over 400 s and plateaus")
                .expectedGrowthPattern("ramp_then_plateau")
                .expectedMemoryDomain("native")
                .expectedDetection("H_native: bounded ramp then plateau")
                .retentionMechanism("Pool capped at 80 buffers; no new buffers after 400 s")
                .classificationRationale("Native memory has an explicit capacity/rotation/replace bound or is not retained at all.")
                .leakTypes("")
                .combination("AbsthBaseChurn+AbsthNativeMech.DirectPoolRamp")
                .param("churnKiB", 72)
                .param("serviceMs", 15.0)
                .param("targetCount", 80)
                .param("unitMiB", 1)
                .param("rampSec", 400)
                .profile(GrowthProfile.constant())
                .load(60.0, 7.0)
                .seed(45013L)
                .mechanism(AbsthBaseChurn::new)
                .mechanism(AbsthNativeMech.DirectPoolRamp::new)
                .build();
    }
}
