package apps.a_bullet_straight_to_the_heart_controlling_stake;

import lab.appkit.App;
import lab.appkit.AppDefinition;
import lab.appkit.GrowthProfile;

/** ABSTH_NATIVE_BENIGN_11: Bounded 48 x 1 MiB direct buffer cache with one buffer replaced every 10 s */
public final class NativeBenign11 {
    private NativeBenign11() { }

    public static void main(String[] args) {
        App.run(define());
    }

    public static AppDefinition define() {
        return AppDefinition.of("ABSTH_NATIVE_BENIGN_11", "benign", "bounded_direct_refresh_48m")
                .description("Bounded 48 x 1 MiB direct buffer cache with one buffer replaced every 10 s")
                .expected("Direct memory stays bounded around 48 MiB with slow replacement")
                .expectedGrowthPattern("plateau")
                .expectedMemoryDomain("native")
                .expectedDetection("H_native: bounded direct cache plateau")
                .retentionMechanism("Capacity 48 with explicit eviction of least-recent entries; bounded replacement rate")
                .classificationRationale("Native memory has an explicit capacity/rotation/replace bound or is not retained at all.")
                .leakTypes("")
                .combination("AbsthBaseChurn+AbsthNativeMech.BoundedLruDirect")
                .param("churnKiB", 92)
                .param("serviceMs", 15.0)
                .param("capacityItems", 48)
                .param("unitMiB", 1)
                .param("refreshEverySec", 10)
                .param("refreshCount", 1)
                .profile(GrowthProfile.constant())
                .load(64.0, 8.0)
                .seed(45011L)
                .mechanism(AbsthBaseChurn::new)
                .mechanism(AbsthNativeMech.BoundedLruDirect::new)
                .build();
    }
}
