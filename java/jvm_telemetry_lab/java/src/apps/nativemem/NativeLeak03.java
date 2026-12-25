package apps.nativemem;

import lab.appkit.App;
import lab.appkit.AppDefinition;
import lab.appkit.GrowthProfile;

/**
 * NATIVE_LEAK_03: отложенная утечка direct ByteBuffer — 600 с плоско, затем
 * по 4 MiB каждые 45 с.
 */
public final class NativeLeak03 {
    public static void main(String[] args) {
        App.run(define());
    }

    public static AppDefinition define() {
        return AppDefinition.of("NATIVE_LEAK_03", "leak", "offheap_accumulation")
                .description("Delayed Direct ByteBuffer leak: flat for 600 s, then 4 MiB every 45 s")
                .expected("Direct memory is flat for 10 minutes, then grows linearly to about 104 MiB")
                .expectedGrowthPattern("delayed")
                .expectedMemoryDomain("native")
                .expectedDetection("H_native: delayed direct-memory growth; heap flat")
                .retentionMechanism("after 600 s retain a 4 MiB direct buffer every 45 s")
                .classificationRationale("delayed unbounded retention of direct memory")
                .leakTypes("Direct ByteBuffer")
                .combination("single:DirectByteBufferDelayedLeak")
                .param("unitMiB", 4)
                .param("periodSec", 45)
                .param("delaySec", 600)
                .param("maxAllocs", 100)
                .param("churnKiB", 24)
                .profile(GrowthProfile.constant())
                .load(30.0, 4.0)
                .seed(8103L)
                .mechanism(NativeLeakMech.DirectBufferStepLeak::new)
                .build();
    }
}
