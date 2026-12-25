package apps.metaspace;

import lab.appkit.App;
import lab.appkit.AppDefinition;
import lab.appkit.GrowthProfile;

/**
 * MS_BENIGN_03: стабильный набор классов — новых классов нет, только
 * короткоживущий heap-churn.
 */
public final class MetaBenign03 {
    public static void main(String[] args) {
        App.run(define());
    }

    public static AppDefinition define() {
        return AppDefinition.of("MS_BENIGN_03", "benign", "benign_stable")
                .description("Stable class set: no dynamic class loading, only heap churn")
                .expected("Metaspace is flat; heap remains bounded")
                .expectedGrowthPattern("constant")
                .expectedMemoryDomain("metaspace")
                .expectedDetection("H_meta: flat Metaspace, no class-loading trend")
                .retentionMechanism("no new classes; existing class set is reused")
                .classificationRationale("no class metadata growth")
                .leakTypes("")
                .combination("single:StableClasses")
                .param("churnKiB", 24)
                .profile(GrowthProfile.constant())
                .load(50.0, 4.0)
                .seed(7203L)
                .mechanism(MetaLeakMech.StableClasses::new)
                .build();
    }
}
