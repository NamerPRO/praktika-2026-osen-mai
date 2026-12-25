package apps.nativemem;

import lab.appkit.App;
import lab.appkit.AppDefinition;
import lab.appkit.GrowthProfile;

/**
 * NATIVE_BENIGN_02: короткоживущие direct-буферы по 24 KiB на запрос без
 * удержания; Cleaner освобождает память после GC.
 */
public final class NativeBenign02 {
    public static void main(String[] args) {
        App.run(define());
    }

    public static AppDefinition define() {
        return AppDefinition.of("NATIVE_BENIGN_02", "benign", "benign_churn")
                .description("Direct-buffer churn: 24 KiB per request with no retention")
                .expected("Direct memory oscillates and stays bounded after Cleaner/GC; no sustained growth")
                .expectedGrowthPattern("constant")
                .expectedMemoryDomain("native")
                .expectedDetection("H_native: high direct allocation churn without a sustained trend")
                .retentionMechanism("per-request direct buffer becomes unreachable immediately; Cleaner frees it after GC")
                .classificationRationale("short-lived native churn, not retention")
                .leakTypes("")
                .combination("single:DirectBufferChurnBenign")
                .param("bufferKiB", 24)
                .param("churnKiB", 64)
                .profile(GrowthProfile.constant())
                .load(50.0, 6.0)
                .seed(8202L)
                .mechanism(NativeLeakMech.DirectBufferChurnBenign::new)
                .build();
    }
}
