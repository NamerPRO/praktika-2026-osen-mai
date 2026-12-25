package apps.nativemem;

import lab.appkit.App;
import lab.appkit.AppDefinition;
import lab.appkit.GrowthProfile;

/**
 * NATIVE_LEAK_02: per-request утечка direct ByteBuffer — по 2 KiB на запрос
 * в неограниченную очередь.
 */
public final class NativeLeak02 {
    public static void main(String[] args) {
        App.run(define());
    }

    public static AppDefinition define() {
        return AppDefinition.of("NATIVE_LEAK_02", "leak", "offheap_accumulation")
                .description("Per-request Direct ByteBuffer queue: 2 KiB retained per request")
                .expected("Direct memory grows linearly to about 105 MiB at 30 rps; heap stays flat")
                .expectedGrowthPattern("linear")
                .expectedMemoryDomain("native")
                .expectedDetection("H_native: direct buffer count/capacity grows with request count")
                .retentionMechanism("each request allocates a 2048-byte direct buffer and appends it to an unbounded queue")
                .classificationRationale("per-request direct buffers stay reachable; Cleaner cannot free them")
                .leakTypes("Direct ByteBuffer")
                .combination("single:DirectByteBufferRequestLeak")
                .param("bufferBytes", 2048)
                .param("maxBuffers", 200000)
                .param("churnKiB", 24)
                .profile(GrowthProfile.constant())
                .load(30.0, 4.0)
                .seed(8102L)
                .mechanism(NativeLeakMech.DirectBufferRequestLeak::new)
                .build();
    }
}
