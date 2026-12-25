package apps.a_bullet_straight_to_the_heart_controlling_stake;

import lab.appkit.App;
import lab.appkit.AppDefinition;
import lab.appkit.GrowthProfile;

/** ABSTH_HEAP_LEAK_03: Slow linear heap leak: versioned snapshot chain retains previous pointers and 768 B payloads */
public final class HeapLeak03 {
    private HeapLeak03() { }

    public static void main(String[] args) {
        App.run(define());
    }

    public static AppDefinition define() {
        return AppDefinition.of("ABSTH_HEAP_LEAK_03", "leak", "slow_heap_version_chain")
                .description("Slow linear heap leak: versioned snapshot chain retains previous pointers and 768 B payloads")
                .expected("Heap/OldGen grow steadily by about 47 MiB net over 1800 s; no OOM")
                .expectedGrowthPattern("linear")
                .expectedMemoryDomain("heap")
                .expectedDetection("Positive OldGen growth from version history retention")
                .retentionMechanism("Each request creates a VersionNode linked to the previous version and retained in a list")
                .classificationRationale("Application-owned strong references have no release path; OldGen grows over the window.")
                .leakTypes("VersionChainRetention")
                .combination("AbsthBaseChurn+AbsthHeapMech.VersionChainRetention")
                .param("churnKiB", 24)
                .param("serviceMs", 0.0)
                .param("payloadBytes", 768)
                .profile(GrowthProfile.constant())
                .load(32.0, 4.0)
                .seed(42003L)
                .mechanism(AbsthBaseChurn::new)
                .mechanism(AbsthHeapMech.VersionChainRetention::new)
                .build();
    }
}
