package apps.metaspace;

import lab.appkit.App;
import lab.appkit.AppDefinition;
import lab.appkit.GrowthProfile;

/**
 * MS_BENIGN_01: ограниченный прогрев — 256 hidden-классов за 120 с, затем
 * плато (benign-контроль для Metaspace).
 */
public final class MetaBenign01 {
    public static void main(String[] args) {
        App.run(define());
    }

    public static AppDefinition define() {
        return AppDefinition.of("MS_BENIGN_01", "benign", "benign_warmup")
                .description("Bounded class warm-up: 256 hidden classes over 120 s, then flat")
                .expected("Metaspace ramps by less than 1 MiB during warm-up and plateaus; no further class growth")
                .expectedGrowthPattern("ramp_then_plateau")
                .expectedMemoryDomain("metaspace")
                .expectedDetection("H_meta: bounded warm-up plateau, no sustained growth")
                .retentionMechanism("bounded set of 256 hidden classes retained; no new classes after 120 s")
                .classificationRationale("bounded warm-up without unbounded retention")
                .leakTypes("")
                .combination("single:BoundedWarmup")
                .param("totalClasses", 256)
                .param("warmupSec", 120)
                .param("churnKiB", 24)
                .profile(GrowthProfile.constant())
                .load(40.0, 4.0)
                .seed(7201L)
                .mechanism(MetaLeakMech.BoundedWarmup::new)
                .build();
    }
}
