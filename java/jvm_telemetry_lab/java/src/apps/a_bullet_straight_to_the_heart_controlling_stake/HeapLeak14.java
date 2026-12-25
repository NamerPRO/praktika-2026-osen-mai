package apps.a_bullet_straight_to_the_heart_controlling_stake;

import lab.appkit.App;
import lab.appkit.AppDefinition;
import lab.appkit.GrowthProfile;

/** ABSTH_HEAP_LEAK_14: Mixed retention graph: generated map keys, 512 B payload, long[] stamps and tag strings retained */
public final class HeapLeak14 {
    private HeapLeak14() { }

    public static void main(String[] args) {
        App.run(define());
    }

    public static AppDefinition define() {
        return AppDefinition.of("ABSTH_HEAP_LEAK_14", "leak", "mixed_key_map_payload_retention")
                .description("Mixed retention graph: generated map keys, 512 B payload, long[] stamps and tag strings retained")
                .expected("Heap/OldGen grow steadily by about 46 MiB over 1800 s")
                .expectedGrowthPattern("linear")
                .expectedMemoryDomain("heap")
                .expectedDetection("Positive OldGen growth from mixed key/entry/payload retention")
                .retentionMechanism("Generated tenant/request keys and entries are stored in a strong HashMap without eviction")
                .classificationRationale("Application-owned strong references have no release path; OldGen grows over the window.")
                .leakTypes("MixedKeyMapLeak")
                .combination("AbsthBaseChurn+AbsthHeapMech.MixedKeyMapLeak")
                .param("churnKiB", 20)
                .param("serviceMs", 0.0)
                .param("payloadBytes", 512)
                .profile(GrowthProfile.constant())
                .load(34.0, 5.0)
                .seed(42014L)
                .mechanism(AbsthBaseChurn::new)
                .mechanism(AbsthHeapMech.MixedKeyMapLeak::new)
                .build();
    }
}
