package apps.a_bullet_straight_to_the_heart_controlling_stake;

import lab.appkit.App;
import lab.appkit.AppDefinition;
import lab.appkit.GrowthProfile;

/** ABSTH_HEAP_BENIGN_01: High-load heap churn only: 72 KiB short-lived byte[] per request at 64 rps, no retained collection */
public final class HeapBenign01 {
    private HeapBenign01() { }

    public static void main(String[] args) {
        App.run(define());
    }

    public static AppDefinition define() {
        return AppDefinition.of("ABSTH_HEAP_BENIGN_01", "benign", "high_churn_no_retention")
                .description("High-load heap churn only: 72 KiB short-lived byte[] per request at 64 rps, no retained collection")
                .expected("Heap live set stays small; allocation churn and Young GC rate stay high without any sustained retention")
                .expectedGrowthPattern("constant")
                .expectedMemoryDomain("heap")
                .expectedDetection("High allocation rate and GC frequency in the heap domain, no unbounded OldGen/heap growth")
                .retentionMechanism("No application-owned retention; each request payload becomes unreachable immediately")
                .classificationRationale("The live set has an explicit upper bound, eviction, expiry, full release, or reuse path.")
                .leakTypes("")
                .combination("AbsthBaseChurn+AbsthHeapMech.NoRetention")
                .param("churnKiB", 72)
                .param("serviceMs", 14.0)
                .profile(GrowthProfile.constant())
                .load(64.0, 7.0)
                .seed(41001L)
                .mechanism(AbsthBaseChurn::new)
                .mechanism(AbsthHeapMech.NoRetention::new)
                .build();
    }
}
