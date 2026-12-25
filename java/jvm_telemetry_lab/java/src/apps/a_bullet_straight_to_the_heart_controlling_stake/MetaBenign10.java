package apps.a_bullet_straight_to_the_heart_controlling_stake;

import lab.appkit.App;
import lab.appkit.AppDefinition;
import lab.appkit.GrowthProfile;

/** ABSTH_META_BENIGN_10: Rotating bounded hidden-class pool: 10 new classes every 20 s, only 100 newest retained, 90 batches total */
public final class MetaBenign10 {
    private MetaBenign10() { }

    public static void main(String[] args) {
        App.run(define());
    }

    public static AppDefinition define() {
        return AppDefinition.of("ABSTH_META_BENIGN_10", "benign", "bounded_hidden_pool_rotation")
                .description("Rotating bounded hidden-class pool: 10 new classes every 20 s, only 100 newest retained, 90 batches total")
                .expected("Metaspace oscillates within a bounded range and stops creating after 1800 s; total classes bounded at 900")
                .expectedGrowthPattern("sawtooth")
                .expectedMemoryDomain("metaspace")
                .expectedDetection("H_meta: bounded rotation with eviction, no unbounded class growth")
                .retentionMechanism("Only the newest 100 classes are retained; total creation is capped at 900 classes")
                .classificationRationale("Class metadata has an explicit warm-up budget, cache capacity, rotation bound, or no dynamic loading.")
                .leakTypes("")
                .combination("AbsthBaseChurn+AbsthMetaMech.BoundedHiddenPoolRotate")
                .param("churnKiB", 76)
                .param("serviceMs", 15.0)
                .param("batchSize", 10)
                .param("batchEverySec", 20)
                .param("maxRetained", 100)
                .param("maxBatches", 90)
                .param("template", "A")
                .profile(GrowthProfile.constant())
                .load(60.0, 8.0)
                .seed(43010L)
                .mechanism(AbsthBaseChurn::new)
                .mechanism(AbsthMetaMech.BoundedHiddenPoolRotate::new)
                .build();
    }
}
