package apps.a_bullet_straight_to_the_heart_controlling_stake;

import lab.appkit.App;
import lab.appkit.AppDefinition;
import lab.appkit.GrowthProfile;

/** ABSTH_NATIVE_BENIGN_07: Periodic remap of four 8 MiB regions (32 MiB) every 240 s; old mapping array is dropped */
public final class NativeBenign07 {
    private NativeBenign07() { }

    public static void main(String[] args) {
        App.run(define());
    }

    public static AppDefinition define() {
        return AppDefinition.of("ABSTH_NATIVE_BENIGN_07", "benign", "mapped_multi_region_replace")
                .description("Periodic remap of four 8 MiB regions (32 MiB) every 240 s; old mapping array is dropped")
                .expected("Mapped memory bounded near 32-64 MiB with periodic replacement")
                .expectedGrowthPattern("sawtooth")
                .expectedMemoryDomain("native")
                .expectedDetection("H_native: bounded mapped regions, no sustained growth")
                .retentionMechanism("Only the current array of 4 mappings is held; previous mappings are replaced and become unreachable")
                .classificationRationale("Native memory has an explicit capacity/rotation/replace bound or is not retained at all.")
                .leakTypes("")
                .combination("AbsthBaseChurn+AbsthNativeMech.MappedPeriodicReplace")
                .param("churnKiB", 76)
                .param("serviceMs", 15.0)
                .param("regionCount", 4)
                .param("mapMiB", 8)
                .param("periodSec", 240)
                .profile(GrowthProfile.constant())
                .load(60.0, 7.0)
                .seed(45007L)
                .mechanism(AbsthBaseChurn::new)
                .mechanism(AbsthNativeMech.MappedPeriodicReplace::new)
                .build();
    }
}
