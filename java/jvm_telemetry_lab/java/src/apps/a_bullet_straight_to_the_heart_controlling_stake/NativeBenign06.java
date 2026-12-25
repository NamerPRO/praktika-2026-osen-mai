package apps.a_bullet_straight_to_the_heart_controlling_stake;

import lab.appkit.App;
import lab.appkit.AppDefinition;
import lab.appkit.GrowthProfile;

/** ABSTH_NATIVE_BENIGN_06: Periodic remap of one 16 MiB file region every 180 s; only the current mapping is retained */
public final class NativeBenign06 {
    private NativeBenign06() { }

    public static void main(String[] args) {
        App.run(define());
    }

    public static AppDefinition define() {
        return AppDefinition.of("ABSTH_NATIVE_BENIGN_06", "benign", "mapped_single_region_replace")
                .description("Periodic remap of one 16 MiB file region every 180 s; only the current mapping is retained")
                .expected("Mapped memory stays bounded around 16-32 MiB while the old mapping is replaced and unmapped after GC")
                .expectedGrowthPattern("sawtooth")
                .expectedMemoryDomain("native")
                .expectedDetection("H_native: periodic bounded mapped memory with single live reference")
                .retentionMechanism("A new 16 MiB mapping replaces the previous reference each 180 s; old mapping becomes unreachable")
                .classificationRationale("Native memory has an explicit capacity/rotation/replace bound or is not retained at all.")
                .leakTypes("")
                .combination("AbsthBaseChurn+AbsthNativeMech.MappedPeriodicReplace")
                .param("churnKiB", 80)
                .param("serviceMs", 15.0)
                .param("regionCount", 1)
                .param("mapMiB", 16)
                .param("periodSec", 180)
                .profile(GrowthProfile.constant())
                .load(62.0, 8.0)
                .seed(45006L)
                .mechanism(AbsthBaseChurn::new)
                .mechanism(AbsthNativeMech.MappedPeriodicReplace::new)
                .build();
    }
}
