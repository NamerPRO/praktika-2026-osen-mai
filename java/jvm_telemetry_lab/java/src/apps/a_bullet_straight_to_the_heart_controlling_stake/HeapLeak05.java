package apps.a_bullet_straight_to_the_heart_controlling_stake;

import lab.appkit.App;
import lab.appkit.AppDefinition;
import lab.appkit.GrowthProfile;

/** ABSTH_HEAP_LEAK_05: Slow heap leak: unresolved CompletableFuture + callback + payload retained per request */
public final class HeapLeak05 {
    private HeapLeak05() { }

    public static void main(String[] args) {
        App.run(define());
    }

    public static AppDefinition define() {
        return AppDefinition.of("ABSTH_HEAP_LEAK_05", "leak", "pending_future_callback_retention")
                .description("Slow heap leak: unresolved CompletableFuture + callback + payload retained per request")
                .expected("Heap/OldGen grow steadily by about 46 MiB over 1800 s")
                .expectedGrowthPattern("linear")
                .expectedMemoryDomain("heap")
                .expectedDetection("Positive OldGen growth from pending asynchronous operations")
                .retentionMechanism("Each request registers a future completion callback and stores the unresolved future with its payload")
                .classificationRationale("Application-owned strong references have no release path; OldGen grows over the window.")
                .leakTypes("PendingFutureLeak")
                .combination("AbsthBaseChurn+AbsthHeapMech.PendingFutureLeak")
                .param("churnKiB", 20)
                .param("serviceMs", 0.0)
                .param("payloadBytes", 576)
                .profile(GrowthProfile.constant())
                .load(34.0, 4.0)
                .seed(42005L)
                .mechanism(AbsthBaseChurn::new)
                .mechanism(AbsthHeapMech.PendingFutureLeak::new)
                .build();
    }
}
