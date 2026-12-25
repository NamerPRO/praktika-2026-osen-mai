package apps.benign;

import lab.appkit.App;
import lab.appkit.AppDefinition;
import lab.appkit.GrowthProfile;
import lab.appkit.mech.Benign;

/**
 * Нормальный прогрев 15 с с последующей стабилизацией (BENIGN_003)
 *
 * <p>Тип сценария: benign; класс: benign_warmup.
 * Домен памяти: heap.
 * Механизм: интенсивный прогрев с последующей стабилизацией.</p>
 *
 * <p>Ожидаемое поведение: рост только в прогрев, затем плато</p>
 * <p>Ожидаемые телеметрические признаки: Warmup: CLEAN_CASE, Tw около прогрева</p>
 *
 * <p>Авторская разметка сгенерирована tools/gen_apps.py; логика сценария задаётся исключительно составом механизмов и параметрами.</p>
 */
public final class Benign003 {
    public static void main(String[] args) {
        App.run(define());
    }

    public static AppDefinition define() {
        return AppDefinition.of("BENIGN_003", "benign", "benign_warmup")
                .description("Нормальный прогрев 15 с с последующей стабилизацией")
                .expected("рост только в прогрев, затем плато")
                .expectedGrowthPattern("warmup_then_flat")
                .expectedMemoryDomain("heap")
                .expectedDetection("Warmup: CLEAN_CASE, Tw около прогрева")
                .retentionMechanism("интенсивный прогрев с последующей стабилизацией")
                .classificationRationale("рост только в прогрев, затем плато")
                .leakTypes("")
                .combination("single:WarmupThenStable")
                .param("stableKiB", 4)
                .param("warmKiB", 512)
                .param("warmupSec", 15)
                .profile(GrowthProfile.constant())
                .load(60.0, 4.0)
                .seed(1051L)
                .mechanism(Benign.WarmupThenStable::new)
                .build();
    }
}
