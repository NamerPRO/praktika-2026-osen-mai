package apps.a_bullet_straight_to_the_heart_controlling_stake;

import lab.appkit.App;
import lab.appkit.AppDefinition;
import lab.appkit.GrowthProfile;

/** ABSTH_HEAP_LEAK_15: Stepwise heap leak: retains a new 8 MiB snapshot (64 x 128 KiB arrays) every 300 s */
public final class HeapLeak15 {
    private HeapLeak15() { }

    public static void main(String[] args) {
        App.run(define());
    }

    public static AppDefinition define() {
        return AppDefinition.of("ABSTH_HEAP_LEAK_15", "leak", "periodic_snapshot_step_retention")
                .description("Stepwise heap leak: retains a new 8 MiB snapshot (64 x 128 KiB arrays) every 300 s")
                .expected("Heap grows in 8 MiB staircase steps to 48 MiB net by 1500 s and stays there")
                .expectedGrowthPattern("stepwise")
                .expectedMemoryDomain("heap")
                .expectedDetection("Stepwise positive OldGen growth")
                .retentionMechanism("Each 300 s a complete 8 MiB snapshot is created, touched and held strongly forever")
                .classificationRationale("Application-owned strong references have no release path; OldGen grows over the window.")
                .leakTypes("PeriodicSnapshotStepLeak")
                .combination("AbsthBaseChurn+AbsthHeapMech.PeriodicSnapshotStepLeak")
                .param("churnKiB", 22)
                .param("serviceMs", 0.0)
                .param("snapshotMiB", 8)
                .param("everySec", 300)
                .param("maxSnapshots", 6)
                .profile(GrowthProfile.constant())
                .load(30.0, 4.0)
                .seed(42015L)
                .mechanism(AbsthBaseChurn::new)
                .mechanism(AbsthHeapMech.PeriodicSnapshotStepLeak::new)
                .build();
    }
}
