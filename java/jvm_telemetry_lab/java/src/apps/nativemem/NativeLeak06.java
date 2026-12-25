package apps.nativemem;

import lab.appkit.App;
import lab.appkit.AppDefinition;
import lab.appkit.GrowthProfile;

/**
 * NATIVE_LEAK_06: утечка direct ByteBuffer с частичным освобождением — из 4
 * буферов по 2 MiB каждый 4-й не удерживается; net-growth ~1.5 MiB/30 с.
 */
public final class NativeLeak06 {
    public static void main(String[] args) {
        App.run(define());
    }

    public static AppDefinition define() {
        return AppDefinition.of("NATIVE_LEAK_06", "leak", "offheap_accumulation")
                .description("Direct ByteBuffer partial-release leak: 3 of 4 buffers retained, net 1.5 MiB per 30 s")
                .expected("Direct memory grows linearly to about 90 MiB net while allocator churns; heap stays flat")
                .expectedGrowthPattern("linear")
                .expectedMemoryDomain("native")
                .expectedDetection("H_native: net direct-memory growth with periodic drops of unreachable buffers")
                .retentionMechanism("every 30 s allocate a 2 MiB direct buffer; every 4th is dropped, the others are retained")
                .classificationRationale("leaky eviction policy retains 75% of direct allocations")
                .leakTypes("Direct ByteBuffer Partial Release")
                .combination("single:DirectByteBufferPartialReleaseLeak")
                .param("unitMiB", 2)
                .param("periodSec", 30)
                .param("freeEvery", 4)
                .param("delaySec", 0)
                .param("maxAllocs", 200)
                .param("churnKiB", 24)
                .profile(GrowthProfile.constant())
                .load(30.0, 4.0)
                .seed(8106L)
                .mechanism(NativeLeakMech.DirectBufferPartialReleaseLeak::new)
                .build();
    }
}
