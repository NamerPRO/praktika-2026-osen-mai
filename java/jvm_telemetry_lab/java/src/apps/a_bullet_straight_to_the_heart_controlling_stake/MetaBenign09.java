package apps.a_bullet_straight_to_the_heart_controlling_stake;

import lab.appkit.App;
import lab.appkit.AppDefinition;
import lab.appkit.GrowthProfile;

/** ABSTH_META_BENIGN_09: Stable class set: no dynamic class loading, only high heap churn */
public final class MetaBenign09 {
    private MetaBenign09() { }

    public static void main(String[] args) {
        App.run(define());
    }

    public static AppDefinition define() {
        return AppDefinition.of("ABSTH_META_BENIGN_09", "benign", "stable_classes_high_churn")
                .description("Stable class set: no dynamic class loading, only high heap churn")
                .expected("Metaspace is flat throughout the window")
                .expectedGrowthPattern("constant")
                .expectedMemoryDomain("metaspace")
                .expectedDetection("H_meta: flat Metaspace, no class-loading trend")
                .retentionMechanism("No dynamic classes are generated; the existing class set is reused")
                .classificationRationale("Class metadata has an explicit warm-up budget, cache capacity, rotation bound, or no dynamic loading.")
                .leakTypes("")
                .combination("AbsthBaseChurn+AbsthMetaMech.StableClasses")
                .param("churnKiB", 84)
                .param("serviceMs", 15.0)
                .profile(GrowthProfile.constant())
                .load(62.0, 8.0)
                .seed(43009L)
                .mechanism(AbsthBaseChurn::new)
                .mechanism(AbsthMetaMech.StableClasses::new)
                .build();
    }
}
