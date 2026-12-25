package apps.benign;

import lab.appkit.App;
import lab.appkit.AppDefinition;
import lab.appkit.GrowthProfile;
import lab.appkit.mech.Benign;

/**
 * Затяжной прогрев 90 с (типичный для тяжёлого сервиса) (BENIGN_005)
 *
 * <p>Тип сценария: benign; класс: benign_warmup.
 * Домен памяти: heap.
 * Механизм: интенсивный прогрев с последующей стабилизацией.</p>
 *
 * <p>Ожидаемое поведение: долгий период прогрева; важно не принять его за утечку</p>
 * <p>Ожидаемые телеметрические признаки: Warmup: Tw большой; короткая запись даст INSUFFICIENT_WARMUP</p>
 *
 * <p>Авторская разметка сгенерирована tools/gen_apps.py; логика сценария задаётся исключительно составом механизмов и параметрами.</p>
 */
public final class Benign005 {
    public static void main(String[] args) {
        App.run(define());
    }

    public static AppDefinition define() {
        return AppDefinition.of("BENIGN_005", "benign", "benign_warmup")
                .description("Затяжной прогрев 90 с (типичный для тяжёлого сервиса)")
                .expected("долгий период прогрева; важно не принять его за утечку")
                .expectedGrowthPattern("warmup_then_flat")
                .expectedMemoryDomain("heap")
                .expectedDetection("Warmup: Tw большой; короткая запись даст INSUFFICIENT_WARMUP")
                .retentionMechanism("интенсивный прогрев с последующей стабилизацией")
                .classificationRationale("рост только в прогрев, затем плато")
                .leakTypes("")
                .combination("single:WarmupThenStable")
                .param("stableKiB", 2)
                .param("warmKiB", 256)
                .param("warmupSec", 90)
                .profile(GrowthProfile.constant())
                .load(40.0, 4.0)
                .seed(1085L)
                .mechanism(Benign.WarmupThenStable::new)
                .build();
    }
}
