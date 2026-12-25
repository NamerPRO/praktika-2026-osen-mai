package apps.newtests;

import lab.appkit.App;
import lab.appkit.AppDefinition;
import lab.appkit.GrowthProfile;

/** NEWTESTS: per-request retained size grows with time. */
public final class NtLeakAccel {
    public static void main(String[] args) {
        App.run(define());
    }

    public static AppDefinition define() {
        return AppDefinition.of("NT_LEAK_ACCEL", "leak", "unbounded_growth")
                .description("Accelerating retention: retained bytes per request increase")
                .expected("concave/convex growth; tests linear Theil-Sen on accelerating data")
                .expectedGrowthPattern("accelerating")
                .expectedMemoryDomain("heap")
                .expectedDetection("G1: high later slope; global slope may understate risk")
                .retentionMechanism("retain 1 KiB + 2 B/s per request")
                .classificationRationale("controlled accelerating leak")
                .leakTypes("Accelerating Retention")
                .combination("single:AcceleratingRetention")
                .param("bytesPerRequest", 1024)
                .param("growthBytesPerSec", 2)
                .profile(GrowthProfile.constant())
                .load(30.0, 4.0)
                .seed(9005L)
                .mechanism(NewMech.AcceleratingRetention::new)
                .build();
    }
}
