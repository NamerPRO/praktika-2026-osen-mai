package apps.a_bullet_straight_to_the_heart_controlling_stake;

import lab.appkit.App;
import lab.appkit.AppDefinition;
import lab.appkit.GrowthProfile;

/** ABSTH_NATIVE_BENIGN_02: Fixed direct-buffer pool: 96 x 1 MiB allocated once and reused per request */
public final class NativeBenign02 {
    private NativeBenign02() { }

    public static void main(String[] args) {
        App.run(define());
    }

    public static AppDefinition define() {
        return AppDefinition.of("ABSTH_NATIVE_BENIGN_02", "benign", "fixed_direct_pool_96m")
                .description("Fixed direct-buffer pool: 96 x 1 MiB allocated once and reused per request")
                .expected("Direct memory flat at about 96 MiB; no sustained growth")
                .expectedGrowthPattern("constant")
                .expectedMemoryDomain("native")
                .expectedDetection("H_native: flat bounded direct pool")
                .retentionMechanism("Fixed 96-buffer direct pool allocated once and reused under high load")
                .classificationRationale("Native memory has an explicit capacity/rotation/replace bound or is not retained at all.")
                .leakTypes("")
                .combination("AbsthBaseChurn+AbsthNativeMech.DirectPoolReuse")
                .param("churnKiB", 80)
                .param("serviceMs", 15.0)
                .param("poolCount", 96)
                .param("unitMiB", 1)
                .profile(GrowthProfile.constant())
                .load(62.0, 8.0)
                .seed(45002L)
                .mechanism(AbsthBaseChurn::new)
                .mechanism(AbsthNativeMech.DirectPoolReuse::new)
                .build();
    }
}
