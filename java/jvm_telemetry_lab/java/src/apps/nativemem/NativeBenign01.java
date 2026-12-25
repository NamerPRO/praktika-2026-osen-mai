package apps.nativemem;

import lab.appkit.App;
import lab.appkit.AppDefinition;
import lab.appkit.GrowthProfile;

/**
 * NATIVE_BENIGN_01: фиксированный пул из 12 direct-буферов по 1 MiB,
 * переиспользуемых запросами.
 */
public final class NativeBenign01 {
    public static void main(String[] args) {
        App.run(define());
    }

    public static AppDefinition define() {
        return AppDefinition.of("NATIVE_BENIGN_01", "benign", "benign_pool_normal")
                .description("Fixed direct-buffer pool: 12 x 1 MiB reused per request")
                .expected("Direct memory is flat at about 12 MiB; heap remains bounded")
                .expectedGrowthPattern("constant")
                .expectedMemoryDomain("native")
                .expectedDetection("H_native: flat direct pool, no growth trend")
                .retentionMechanism("fixed pool of 12 direct buffers is allocated once and reused")
                .classificationRationale("bounded reusable pool, not a leak")
                .leakTypes("")
                .combination("single:DirectBufferPoolBenign")
                .param("poolSize", 12)
                .param("bufferMiB", 1)
                .param("churnKiB", 24)
                .profile(GrowthProfile.constant())
                .load(50.0, 6.0)
                .seed(8201L)
                .mechanism(NativeLeakMech.DirectBufferPoolBenign::new)
                .build();
    }
}
