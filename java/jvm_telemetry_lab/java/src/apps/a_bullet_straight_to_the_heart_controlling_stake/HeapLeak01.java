package apps.a_bullet_straight_to_the_heart_controlling_stake;

import lab.appkit.App;
import lab.appkit.AppDefinition;
import lab.appkit.GrowthProfile;

/** ABSTH_HEAP_LEAK_01: Slow linear heap leak: 768 B per request retained in a strong ArrayList at 36 rps */
public final class HeapLeak01 {
    private HeapLeak01() { }

    public static void main(String[] args) {
        App.run(define());
    }

    public static AppDefinition define() {
        return AppDefinition.of("ABSTH_HEAP_LEAK_01", "leak", "slow_heap_list_retention")
                .description("Slow linear heap leak: 768 B per request retained in a strong ArrayList at 36 rps")
                .expected("Heap/OldGen grow steadily by about 49 MiB over 1800 s; no OOM")
                .expectedGrowthPattern("linear")
                .expectedMemoryDomain("heap")
                .expectedDetection("Positive OldGen/heap growth, F1/F3 signals in heap domain")
                .retentionMechanism("Per-request byte[] payloads are appended to an unbounded strong ArrayList")
                .classificationRationale("Application-owned strong references have no release path; OldGen grows over the window.")
                .leakTypes("ListRetention")
                .combination("AbsthBaseChurn+AbsthHeapMech.ListRetention")
                .param("churnKiB", 20)
                .param("serviceMs", 0.0)
                .param("payloadBytes", 768)
                .param("delaySec", 0)
                .profile(GrowthProfile.constant())
                .load(36.0, 4.0)
                .seed(42001L)
                .mechanism(AbsthBaseChurn::new)
                .mechanism(AbsthHeapMech.ListRetention::new)
                .build();
    }
}
