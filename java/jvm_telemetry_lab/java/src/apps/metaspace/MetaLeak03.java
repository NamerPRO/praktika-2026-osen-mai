package apps.metaspace;

import lab.appkit.App;
import lab.appkit.AppDefinition;
import lab.appkit.GrowthProfile;

/**
 * MS_LEAK_03: утечка hidden-классов — Class-объекты удерживаются, Metaspace
 * растёт линейно (~8 hidden-классов/с).
 */
public final class MetaLeak03 {
    public static void main(String[] args) {
        App.run(define());
    }

    public static AppDefinition define() {
        return AppDefinition.of("MS_LEAK_03", "leak", "metaspace_growth")
                .description("Hidden Class Leak: retained hidden classes, steady 8 classes/s")
                .expected("Metaspace grows linearly to about 40-45 MiB; heap stays flat; loaded classes grow")
                .expectedGrowthPattern("linear")
                .expectedMemoryDomain("metaspace")
                .expectedDetection("H_meta: Metaspace grows with retained hidden classes; heap flat")
                .retentionMechanism("MethodHandles.Lookup.defineHiddenClass creates unique hidden classes; Class objects are retained in a list")
                .classificationRationale("hidden class metadata stays reachable through retained Class objects and cannot be unloaded")
                .leakTypes("Hidden Class Leak")
                .combination("single:HiddenClassLeak")
                .param("baseClassesPerBatch", 8)
                .param("growthPerBatch", 0.0)
                .param("batchEverySec", 1)
                .param("delaySec", 0)
                .param("maxPerBatch", 64)
                .param("maxClasses", 60000)
                .param("churnKiB", 24)
                .profile(GrowthProfile.constant())
                .load(30.0, 4.0)
                .seed(7103L)
                .mechanism(MetaLeakMech.HiddenClassLeak::new)
                .build();
    }
}
