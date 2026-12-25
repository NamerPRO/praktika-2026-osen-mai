package apps.benign;

import lab.appkit.App;
import lab.appkit.AppDefinition;
import lab.appkit.GrowthProfile;
import lab.appkit.mech.Benign;

/**
 * Окно дедупликации с TTL 30 с (BENIGN_041)
 *
 * <p>Тип сценария: benign; класс: benign_bounded_cache.
 * Домен памяти: heap.
 * Механизм: окно дедупликации ограничено по времени.</p>
 *
 * <p>Ожидаемое поведение: ключи истекают и удаляются</p>
 * <p>Ожидаемые телеметрические признаки: G1: плато</p>
 *
 * <p>Авторская разметка сгенерирована tools/gen_apps.py; логика сценария задаётся исключительно составом механизмов и параметрами.</p>
 */
public final class Benign041 {
    public static void main(String[] args) {
        App.run(define());
    }

    public static AppDefinition define() {
        return AppDefinition.of("BENIGN_041", "benign", "benign_bounded_cache")
                .description("Окно дедупликации с TTL 30 с")
                .expected("ключи истекают и удаляются")
                .expectedGrowthPattern("constant")
                .expectedMemoryDomain("heap")
                .expectedDetection("G1: плато")
                .retentionMechanism("окно дедупликации ограничено по времени")
                .classificationRationale("ключи истекают и удаляются")
                .leakTypes("")
                .combination("single:IdempotencyCacheTtl")
                .param("ttlSec", 30)
                .profile(GrowthProfile.constant())
                .load(80.0, 4.0)
                .seed(1697L)
                .mechanism(Benign.IdempotencyCacheTtl::new)
                .build();
    }
}
