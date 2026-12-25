package apps.nativemem;

import lab.appkit.App;
import lab.appkit.AppDefinition;
import lab.appkit.GrowthProfile;

/**
 * NATIVE_LEAK_04: ступенчатая утечка MappedByteBuffer — по 6 MiB нового
 * региона файла каждые 120 с.
 */
public final class NativeLeak04 {
    public static void main(String[] args) {
        App.run(define());
    }

    public static AppDefinition define() {
        return AppDefinition.of("NATIVE_LEAK_04", "leak", "offheap_accumulation")
                .description("MappedByteBuffer stepwise leak: 6 MiB region every 120 s")
                .expected("Mapped memory grows in 15 steps to about 90 MiB; heap stays flat")
                .expectedGrowthPattern("stepwise")
                .expectedMemoryDomain("native")
                .expectedDetection("H_native: mapped buffer count/capacity grows; container/native memory grows")
                .retentionMechanism("distinct 6 MiB file regions are mapped and retained; closing the channel does not unmap them")
                .classificationRationale("MappedByteBuffer stays strongly reachable, so mappings persist")
                .leakTypes("Mapped ByteBuffer")
                .combination("single:MappedByteBufferLeak")
                .param("unitMiB", 6)
                .param("periodSec", 120)
                .param("delaySec", 0)
                .param("maxRegions", 16)
                .param("churnKiB", 24)
                .profile(GrowthProfile.constant())
                .load(30.0, 4.0)
                .seed(8104L)
                .mechanism(NativeLeakMech.MappedBufferStepLeak::new)
                .build();
    }
}
