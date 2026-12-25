package apps.a_bullet_straight_to_the_heart_controlling_stake;

import lab.appkit.App;
import lab.appkit.AppDefinition;
import lab.appkit.GrowthProfile;

/** ABSTH_HEAP_LEAK_10: Delayed heap leak: no retention for the first 300 s, then 1024 B per request retained strongly */
public final class HeapLeak10 {
    private HeapLeak10() { }

    public static void main(String[] args) {
        App.run(define());
    }

    public static AppDefinition define() {
        return AppDefinition.of("ABSTH_HEAP_LEAK_10", "leak", "delayed_heap_retention")
                .description("Delayed heap leak: no retention for the first 300 s, then 1024 B per request retained strongly")
                .expected("Heap is flat for 300 s then grows linearly to about 53 MiB net")
                .expectedGrowthPattern("delayed")
                .expectedMemoryDomain("heap")
                .expectedDetection("Flat segment followed by positive OldGen growth")
                .retentionMechanism("After 300 s active time, payloads are appended to a strong unbounded list")
                .classificationRationale("Application-owned strong references have no release path; OldGen grows over the window.")
                .leakTypes("DelayedListRetention")
                .combination("AbsthBaseChurn+AbsthHeapMech.ListRetention")
                .param("churnKiB", 20)
                .param("serviceMs", 0.0)
                .param("payloadBytes", 1024)
                .param("delaySec", 300)
                .profile(GrowthProfile.constant())
                .load(36.0, 4.0)
                .seed(42010L)
                .mechanism(AbsthBaseChurn::new)
                .mechanism(AbsthHeapMech.ListRetention::new)
                .build();
    }
}
