package apps.benign;

import lab.appkit.App;
import lab.appkit.AppDefinition;
import lab.appkit.GrowthProfile;
import lab.appkit.mech.Benign;

/**
 * Короткое окно дедупликации (BENIGN_042)
 *
 * <p>Тип сценария: benign; класс: benign_bounded_cache.
 * Домен памяти: heap.
 * Механизм: окно дедупликации ограничено по времени.</p>
 *
 * <p>Ожидаемое поведение: очень устойчивый объём</p>
 * <p>Ожидаемые телеметрические признаки: стабильно</p>
 *
 * <p>Авторская разметка сгенерирована tools/gen_apps.py; логика сценария задаётся исключительно составом механизмов и параметрами.</p>
 */
public final class Benign042 {
    public static void main(String[] args) {
        App.run(define());
    }

    public static AppDefinition define() {
        return AppDefinition.of("BENIGN_042", "benign", "benign_bounded_cache")
                .description("Короткое окно дедупликации")
                .expected("очень устойчивый объём")
                .expectedGrowthPattern("constant")
                .expectedMemoryDomain("heap")
                .expectedDetection("стабильно")
                .retentionMechanism("окно дедупликации ограничено по времени")
                .classificationRationale("ключи истекают и удаляются")
                .leakTypes("")
                .combination("single:IdempotencyCacheTtl")
                .param("ttlSec", 10)
                .profile(GrowthProfile.constant())
                .load(100.0, 4.0)
                .seed(1714L)
                .mechanism(Benign.IdempotencyCacheTtl::new)
                .build();
    }
}
