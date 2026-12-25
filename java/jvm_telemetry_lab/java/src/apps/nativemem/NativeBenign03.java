package apps.nativemem;

import lab.appkit.App;
import lab.appkit.AppDefinition;
import lab.appkit.GrowthProfile;

/**
 * NATIVE_BENIGN_03: периодический временный mmap 8 MiB, предыдущий регион
 * становится недостижимым и освобождается Cleaner-ом.
 */
public final class NativeBenign03 {
    public static void main(String[] args) {
        App.run(define());
    }

    public static AppDefinition define() {
        return AppDefinition.of("NATIVE_BENIGN_03", "benign", "benign_periodic")
                .description("Periodic temporary mmap: 8 MiB mapping replaced every 180 s")
                .expected("Mapped memory stays bounded around 8-16 MiB; no sustained growth")
                .expectedGrowthPattern("periodic")
                .expectedMemoryDomain("native")
                .expectedDetection("H_native: periodic/bounded mapped memory")
                .retentionMechanism("one current mapping is retained; the previous mapping becomes unreachable and is unmapped after GC")
                .classificationRationale("bounded temporary mapping, not retention")
                .leakTypes("")
                .combination("single:MappedBufferPeriodicBenign")
                .param("mapMiB", 8)
                .param("periodSec", 180)
                .param("churnKiB", 96)
                .profile(GrowthProfile.constant())
                .load(45.0, 6.0)
                .seed(8203L)
                .mechanism(NativeLeakMech.MappedBufferPeriodicBenign::new)
                .build();
    }
}
