package apps.metaspace;

import lab.appkit.App;
import lab.appkit.AppDefinition;
import lab.appkit.GrowthProfile;

/**
 * MS_LEAK_05: ускоряющаяся утечка hidden-классов — размер пачки растёт с
 * 3 до ~17 классов/с, Metaspace растёт выпукло.
 */
public final class MetaLeak05 {
    public static void main(String[] args) {
        App.run(define());
    }

    public static AppDefinition define() {
        return AppDefinition.of("MS_LEAK_05", "leak", "metaspace_growth")
                .description("Accelerating Hidden Class Leak: batch grows from 3 to about 17 classes/s")
                .expected("Metaspace grows with an accelerating (convex) trend to about 50-55 MiB; heap flat")
                .expectedGrowthPattern("accelerating")
                .expectedMemoryDomain("metaspace")
                .expectedDetection("H_meta: late-window Metaspace slope exceeds early-window slope")
                .retentionMechanism("per-second hidden-class batch grows by 0.008 classes/batch; all Class objects retained")
                .classificationRationale("unbounded accelerating retention of class metadata")
                .leakTypes("Hidden Class Leak")
                .combination("single:HiddenClassLeak")
                .param("baseClassesPerBatch", 3)
                .param("growthPerBatch", 0.008)
                .param("batchEverySec", 1)
                .param("delaySec", 0)
                .param("maxPerBatch", 64)
                .param("maxClasses", 60000)
                .param("churnKiB", 24)
                .profile(GrowthProfile.constant())
                .load(30.0, 4.0)
                .seed(7105L)
                .mechanism(MetaLeakMech.HiddenClassLeak::new)
                .build();
    }
}
