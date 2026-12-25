package apps.a_bullet_straight_to_the_heart_controlling_stake;

import lab.appkit.App;
import lab.appkit.AppDefinition;
import lab.appkit.GrowthProfile;

/** ABSTH_HEAP_BENIGN_03: Bounded FIFO ring of 8192 x 1 KiB buffers (8 MiB); a new buffer is appended every 8th request, oldest evicted */
public final class HeapBenign03 {
    private HeapBenign03() { }

    public static void main(String[] args) {
        App.run(define());
    }

    public static AppDefinition define() {
        return AppDefinition.of("ABSTH_HEAP_BENIGN_03", "benign", "bounded_fifo_ring")
                .description("Bounded FIFO ring of 8192 x 1 KiB buffers (8 MiB); a new buffer is appended every 8th request, oldest evicted")
                .expected("Ring fills to about 8 MiB by ~940 s and remains flat while buffers are continuously replaced")
                .expectedGrowthPattern("plateau")
                .expectedMemoryDomain("heap")
                .expectedDetection("Bounded ring occupancy plateau under high load")
                .retentionMechanism("Fixed 8192-entry ring; oldest buffer is removed above capacity; insertion rate limited to every 8th request")
                .classificationRationale("The live set has an explicit upper bound, eviction, expiry, full release, or reuse path.")
                .leakTypes("")
                .combination("AbsthBaseChurn+AbsthHeapSafeMech.BoundedRing")
                .param("churnKiB", 96)
                .param("serviceMs", 14.0)
                .param("valueBytes", 1024)
                .param("maxEntries", 8192)
                .param("insertEveryN", 8)
                .profile(GrowthProfile.constant())
                .load(70.0, 8.0)
                .seed(41003L)
                .mechanism(AbsthBaseChurn::new)
                .mechanism(AbsthHeapSafeMech.BoundedRing::new)
                .build();
    }
}
