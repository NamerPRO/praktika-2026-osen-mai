package apps.benign;

import lab.appkit.App;
import lab.appkit.AppDefinition;
import lab.appkit.GrowthProfile;
import lab.appkit.mech.Benign;

/**
 * Длинное окно дедупликации (BENIGN_043)
 *
 * <p>Тип сценария: benign; класс: benign_bounded_cache.
 * Домен памяти: heap.
 * Механизм: окно дедупликации ограничено по времени.</p>
 *
 * <p>Ожидаемое поведение: медленное накопление с истечением</p>
 * <p>Ожидаемые телеметрические признаки: G1: плато</p>
 *
 * <p>Авторская разметка сгенерирована tools/gen_apps.py; логика сценария задаётся исключительно составом механизмов и параметрами.</p>
 */
public final class Benign043 {
    public static void main(String[] args) {
        App.run(define());
    }

    public static AppDefinition define() {
        return AppDefinition.of("BENIGN_043", "benign", "benign_bounded_cache")
                .description("Длинное окно дедупликации")
                .expected("медленное накопление с истечением")
                .expectedGrowthPattern("constant")
                .expectedMemoryDomain("heap")
                .expectedDetection("G1: плато")
                .retentionMechanism("окно дедупликации ограничено по времени")
                .classificationRationale("ключи истекают и удаляются")
                .leakTypes("")
                .combination("single:IdempotencyCacheTtl")
                .param("ttlSec", 120)
                .profile(GrowthProfile.constant())
                .load(60.0, 4.0)
                .seed(1731L)
                .mechanism(Benign.IdempotencyCacheTtl::new)
                .build();
    }
}
