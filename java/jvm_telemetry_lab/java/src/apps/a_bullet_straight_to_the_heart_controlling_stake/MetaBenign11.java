package apps.a_bullet_straight_to_the_heart_controlling_stake;

import lab.appkit.App;
import lab.appkit.AppDefinition;
import lab.appkit.GrowthProfile;

/** ABSTH_META_BENIGN_11: Epoch-based loader rotation: 400 loaders per 300 s epoch for 4 epochs, old epoch references dropped */
public final class MetaBenign11 {
    private MetaBenign11() { }

    public static void main(String[] args) {
        App.run(define());
    }

    public static AppDefinition define() {
        return AppDefinition.of("ABSTH_META_BENIGN_11", "benign", "epoch_loader_rotation")
                .description("Epoch-based loader rotation: 400 loaders per 300 s epoch for 4 epochs, old epoch references dropped")
                .expected("Metaspace stays bounded per epoch; creation stops at 1200 s and stays flat")
                .expectedGrowthPattern("ramp_then_plateau")
                .expectedMemoryDomain("metaspace")
                .expectedDetection("H_meta: bounded epoch rotation, no sustained growth")
                .retentionMechanism("Each epoch replaces the previous loader list; total creation capped at 1600 classes")
                .classificationRationale("Class metadata has an explicit warm-up budget, cache capacity, rotation bound, or no dynamic loading.")
                .leakTypes("")
                .combination("AbsthBaseChurn+AbsthMetaMech.EpochLoaderRotation")
                .param("churnKiB", 68)
                .param("serviceMs", 15.0)
                .param("epochPeriodSec", 300)
                .param("loadersPerEpoch", 400)
                .param("epochs", 4)
                .profile(GrowthProfile.constant())
                .load(58.0, 7.0)
                .seed(43011L)
                .mechanism(AbsthBaseChurn::new)
                .mechanism(AbsthMetaMech.EpochLoaderRotation::new)
                .build();
    }
}
