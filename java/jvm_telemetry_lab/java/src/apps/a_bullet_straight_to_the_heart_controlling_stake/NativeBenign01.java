package apps.a_bullet_straight_to_the_heart_controlling_stake;

import lab.appkit.App;
import lab.appkit.AppDefinition;
import lab.appkit.GrowthProfile;

/** ABSTH_NATIVE_BENIGN_01: Fixed direct-buffer pool: 48 x 1 MiB allocated once and reused per request */
public final class NativeBenign01 {
    private NativeBenign01() { }

    public static void main(String[] args) {
        App.run(define());
    }

    public static AppDefinition define() {
        return AppDefinition.of("ABSTH_NATIVE_BENIGN_01", "benign", "fixed_direct_pool_48m")
                .description("Fixed direct-buffer pool: 48 x 1 MiB allocated once and reused per request")
                .expected("Direct memory flat at about 48 MiB; no sustained growth")
                .expectedGrowthPattern("constant")
                .expectedMemoryDomain("native")
                .expectedDetection("H_native: flat direct pool, no growth trend")
                .retentionMechanism("Allocated once and reused round-robin; no new native buffers are retained")
                .classificationRationale("Native memory has an explicit capacity/rotation/replace bound or is not retained at all.")
                .leakTypes("")
                .combination("AbsthBaseChurn+AbsthNativeMech.DirectPoolReuse")
                .param("churnKiB", 72)
                .param("serviceMs", 15.0)
                .param("poolCount", 48)
                .param("unitMiB", 1)
                .profile(GrowthProfile.constant())
                .load(60.0, 7.0)
                .seed(45001L)
                .mechanism(AbsthBaseChurn::new)
                .mechanism(AbsthNativeMech.DirectPoolReuse::new)
                .build();
    }
}
