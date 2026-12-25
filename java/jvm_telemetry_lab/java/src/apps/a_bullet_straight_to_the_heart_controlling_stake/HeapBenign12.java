package apps.a_bullet_straight_to_the_heart_controlling_stake;

import lab.appkit.App;
import lab.appkit.AppDefinition;
import lab.appkit.GrowthProfile;

/** ABSTH_HEAP_BENIGN_12: Batch accumulator flushed and cleared every 300 s; 1 KiB item added every 8th request */
public final class HeapBenign12 {
    private HeapBenign12() { }

    public static void main(String[] args) {
        App.run(define());
    }

    public static AppDefinition define() {
        return AppDefinition.of("ABSTH_HEAP_BENIGN_12", "benign", "windowed_batch_flush")
                .description("Batch accumulator flushed and cleared every 300 s; 1 KiB item added every 8th request")
                .expected("Heap oscillates with a 300 s sawtooth bounded by about 2.5 MiB live batch data")
                .expectedGrowthPattern("sawtooth")
                .expectedMemoryDomain("heap")
                .expectedDetection("Bounded periodic sawtooth, no long-term accumulation")
                .retentionMechanism("Batch is explicitly cleared every 300 s; maximum live set is bounded by one window; insertion limited to every 8th request")
                .classificationRationale("The live set has an explicit upper bound, eviction, expiry, full release, or reuse path.")
                .leakTypes("")
                .combination("AbsthBaseChurn+AbsthHeapSafeMech.WindowedBatchFlush")
                .param("churnKiB", 84)
                .param("serviceMs", 14.0)
                .param("valueBytes", 1024)
                .param("flushIntervalSec", 300)
                .param("insertEveryN", 8)
                .profile(GrowthProfile.constant())
                .load(68.0, 8.0)
                .seed(41012L)
                .mechanism(AbsthBaseChurn::new)
                .mechanism(AbsthHeapSafeMech.WindowedBatchFlush::new)
                .build();
    }
}
