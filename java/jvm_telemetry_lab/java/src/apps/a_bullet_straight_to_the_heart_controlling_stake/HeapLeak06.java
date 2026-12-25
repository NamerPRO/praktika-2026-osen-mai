package apps.a_bullet_straight_to_the_heart_controlling_stake;

import lab.appkit.App;
import lab.appkit.AppDefinition;
import lab.appkit.GrowthProfile;

/** ABSTH_HEAP_LEAK_06: Slow heap leak: archive of diagnostic exceptions, context strings and payloads */
public final class HeapLeak06 {
    private HeapLeak06() { }

    public static void main(String[] args) {
        App.run(define());
    }

    public static AppDefinition define() {
        return AppDefinition.of("ABSTH_HEAP_LEAK_06", "leak", "exception_diagnostic_archive")
                .description("Slow heap leak: archive of diagnostic exceptions, context strings and payloads")
                .expected("Heap/OldGen grow steadily by about 45 MiB over 1800 s")
                .expectedGrowthPattern("linear")
                .expectedMemoryDomain("heap")
                .expectedDetection("Positive OldGen growth from diagnostic archive")
                .retentionMechanism("Each request stores an exception object, diagnostic context string and payload in an unbounded archive list")
                .classificationRationale("Application-owned strong references have no release path; OldGen grows over the window.")
                .leakTypes("ExceptionArchiveLeak")
                .combination("AbsthBaseChurn+AbsthHeapMech.ExceptionArchiveLeak")
                .param("churnKiB", 22)
                .param("serviceMs", 0.0)
                .param("payloadBytes", 640)
                .profile(GrowthProfile.constant())
                .load(32.0, 4.0)
                .seed(42006L)
                .mechanism(AbsthBaseChurn::new)
                .mechanism(AbsthHeapMech.ExceptionArchiveLeak::new)
                .build();
    }
}
