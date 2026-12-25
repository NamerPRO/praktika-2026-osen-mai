package apps.a_bullet_straight_to_the_heart_controlling_stake;

import lab.appkit.App;
import lab.appkit.AppDefinition;
import lab.appkit.GrowthProfile;

/** ABSTH_HEAP_BENIGN_08: High-load short-lived DTO/map/list graphs per request; nothing survives the request */
public final class HeapBenign08 {
    private HeapBenign08() { }

    public static void main(String[] args) {
        App.run(define());
    }

    public static AppDefinition define() {
        return AppDefinition.of("ABSTH_HEAP_BENIGN_08", "benign", "short_lived_dto_collections")
                .description("High-load short-lived DTO/map/list graphs per request; nothing survives the request")
                .expected("Heap remains constant apart from GC-managed short-lived allocations")
                .expectedGrowthPattern("constant")
                .expectedMemoryDomain("heap")
                .expectedDetection("High allocation churn, no OldGen/heap accumulation")
                .retentionMechanism("All request DTOs/collections are local and unreachable after the request completes")
                .classificationRationale("The live set has an explicit upper bound, eviction, expiry, full release, or reuse path.")
                .leakTypes("")
                .combination("AbsthBaseChurn+AbsthHeapMech.ShortLivedDtoWork")
                .param("churnKiB", 76)
                .param("serviceMs", 14.0)
                .profile(GrowthProfile.constant())
                .load(65.0, 7.0)
                .seed(41008L)
                .mechanism(AbsthBaseChurn::new)
                .mechanism(AbsthHeapMech.ShortLivedDtoWork::new)
                .build();
    }
}
