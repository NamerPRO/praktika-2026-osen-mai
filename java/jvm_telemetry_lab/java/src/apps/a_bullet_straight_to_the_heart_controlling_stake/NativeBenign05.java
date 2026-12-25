package apps.a_bullet_straight_to_the_heart_controlling_stake;

import lab.appkit.App;
import lab.appkit.AppDefinition;
import lab.appkit.GrowthProfile;

/** ABSTH_NATIVE_BENIGN_05: Bounded direct LRU cache: capacity 64 x 1 MiB, 4 buffers refreshed every 30 s with least-recent eviction */
public final class NativeBenign05 {
    private NativeBenign05() { }

    public static void main(String[] args) {
        App.run(define());
    }

    public static AppDefinition define() {
        return AppDefinition.of("ABSTH_NATIVE_BENIGN_05", "benign", "bounded_lru_direct_64m")
                .description("Bounded direct LRU cache: capacity 64 x 1 MiB, 4 buffers refreshed every 30 s with least-recent eviction")
                .expected("Direct memory stays bounded around 64 MiB with small replacement churn")
                .expectedGrowthPattern("plateau")
                .expectedMemoryDomain("native")
                .expectedDetection("H_native: bounded direct LRU plateau with eviction")
                .retentionMechanism("Fixed capacity 64 entries; eldest/least-recent buffers are evicted on each bounded refresh")
                .classificationRationale("Native memory has an explicit capacity/rotation/replace bound or is not retained at all.")
                .leakTypes("")
                .combination("AbsthBaseChurn+AbsthNativeMech.BoundedLruDirect")
                .param("churnKiB", 88)
                .param("serviceMs", 15.0)
                .param("capacityItems", 64)
                .param("unitMiB", 1)
                .param("refreshEverySec", 30)
                .param("refreshCount", 4)
                .profile(GrowthProfile.constant())
                .load(64.0, 8.0)
                .seed(45005L)
                .mechanism(AbsthBaseChurn::new)
                .mechanism(AbsthNativeMech.BoundedLruDirect::new)
                .build();
    }
}
