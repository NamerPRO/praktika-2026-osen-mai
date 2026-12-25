package apps.metaspace;

import lab.appkit.App;
import lab.appkit.AppDefinition;
import lab.appkit.GrowthProfile;

/**
 * MS_LEAK_04: ступенчатая утечка hidden-классов — по 1000 классов каждые
 * 150 с; Metaspace растёт ступенями.
 */
public final class MetaLeak04 {
    public static void main(String[] args) {
        App.run(define());
    }

    public static AppDefinition define() {
        return AppDefinition.of("MS_LEAK_04", "leak", "metaspace_growth")
                .description("Stepwise Hidden Class Leak: 1000 hidden classes every 150 s")
                .expected("Metaspace grows in staircase steps to about 30-35 MiB; heap stays flat")
                .expectedGrowthPattern("stepwise")
                .expectedMemoryDomain("metaspace")
                .expectedDetection("H_meta: stepwise Metaspace growth with retained hidden classes")
                .retentionMechanism("every 150 s a batch of 1000 unique hidden classes is created and retained")
                .classificationRationale("unbounded stepwise retention of class metadata")
                .leakTypes("Hidden Class Leak")
                .combination("single:HiddenClassLeak")
                .param("baseClassesPerBatch", 1000)
                .param("growthPerBatch", 0.0)
                .param("batchEverySec", 150)
                .param("delaySec", 0)
                .param("maxPerBatch", 2000)
                .param("maxClasses", 60000)
                .param("churnKiB", 24)
                .profile(GrowthProfile.constant())
                .load(30.0, 4.0)
                .seed(7104L)
                .mechanism(MetaLeakMech.HiddenClassLeak::new)
                .build();
    }
}
