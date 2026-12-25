package apps.nativemem;

import lab.appkit.App;
import lab.appkit.AppDefinition;
import lab.appkit.GrowthProfile;

/**
 * NATIVE_LEAK_01: линейная утечка direct ByteBuffer — по 2 MiB каждые 30 с.
 */
public final class NativeLeak01 {
    public static void main(String[] args) {
        App.run(define());
    }

    public static AppDefinition define() {
        return AppDefinition.of("NATIVE_LEAK_01", "leak", "offheap_accumulation")
                .description("Direct ByteBuffer leak: 2 MiB retained every 30 s")
                .expected("Direct memory grows linearly to about 120 MiB; heap stays flat; Cleaner cannot free retained buffers")
                .expectedGrowthPattern("linear")
                .expectedMemoryDomain("native")
                .expectedDetection("H_native: DirectBufferStatistics / direct pool grows; heap flat")
                .retentionMechanism("ByteBuffer.allocateDirect buffers are retained in an unbounded list")
                .classificationRationale("direct memory remains reachable, so Cleaner never frees it")
                .leakTypes("Direct ByteBuffer")
                .combination("single:DirectByteBufferLeak")
                .param("unitMiB", 2)
                .param("periodSec", 30)
                .param("delaySec", 0)
                .param("maxAllocs", 200)
                .param("churnKiB", 24)
                .profile(GrowthProfile.constant())
                .load(30.0, 4.0)
                .seed(8101L)
                .mechanism(NativeLeakMech.DirectBufferStepLeak::new)
                .build();
    }
}
