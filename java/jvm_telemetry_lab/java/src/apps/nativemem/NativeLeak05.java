package apps.nativemem;

import lab.appkit.App;
import lab.appkit.AppDefinition;
import lab.appkit.GrowthProfile;

/**
 * NATIVE_LEAK_05: ускоряющаяся утечка direct ByteBuffer — размер шага растёт
 * с 256 KiB на 48 KiB каждые 30 с; суммарно ~98 MiB за 1800 с.
 */
public final class NativeLeak05 {
    public static void main(String[] args) {
        App.run(define());
    }

    public static AppDefinition define() {
        return AppDefinition.of("NATIVE_LEAK_05", "leak", "offheap_accumulation")
                .description("Accelerating Direct ByteBuffer leak: step size grows from 256 KiB by 48 KiB every 30 s")
                .expected("Direct memory grows with an accelerating trend to about 98 MiB; heap stays flat")
                .expectedGrowthPattern("accelerating")
                .expectedMemoryDomain("native")
                .expectedDetection("H_native: late-window direct-memory slope exceeds early-window slope")
                .retentionMechanism("every 30 s retain a direct buffer whose size grows by 48 KiB per step")
                .classificationRationale("unbounded accelerating retention of direct memory; Cleaner cannot free retained buffers")
                .leakTypes("Direct ByteBuffer")
                .combination("single:DirectByteBufferAcceleratedLeak")
                .param("baseKiB", 256)
                .param("growthKiBPerStep", 48)
                .param("periodSec", 30)
                .param("delaySec", 0)
                .param("maxAllocs", 60)
                .param("churnKiB", 24)
                .profile(GrowthProfile.constant())
                .load(30.0, 4.0)
                .seed(8105L)
                .mechanism(NativeLeakMech.DirectBufferAcceleratedLeak::new)
                .build();
    }
}
