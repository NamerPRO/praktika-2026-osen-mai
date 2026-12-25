package apps.benign;

import lab.appkit.App;
import lab.appkit.AppDefinition;
import lab.appkit.GrowthProfile;
import lab.appkit.mech.Benign;

/**
 * Комбинация: TTL-кэш + окно дедупликации (BENIGN_074)
 *
 * <p>Тип сценария: benign; класс: benign_bounded_cache.
 * Домен памяти: heap.
 * Механизм: кэш с истечением записей по TTL + окно дедупликации ограничено по времени.</p>
 *
 * <p>Ожидаемое поведение: оба ограничены по времени</p>
 * <p>Ожидаемые телеметрические признаки: стабильно</p>
 *
 * <p>Авторская разметка сгенерирована tools/gen_apps.py; логика сценария задаётся исключительно составом механизмов и параметрами.</p>
 */
public final class Benign074 {
    public static void main(String[] args) {
        App.run(define());
    }

    public static AppDefinition define() {
        return AppDefinition.of("BENIGN_074", "benign", "benign_bounded_cache")
                .description("Комбинация: TTL-кэш + окно дедупликации")
                .expected("оба ограничены по времени")
                .expectedGrowthPattern("constant")
                .expectedMemoryDomain("heap")
                .expectedDetection("стабильно")
                .retentionMechanism("кэш с истечением записей по TTL + окно дедупликации ограничено по времени")
                .classificationRationale("записи удаляются, объём ограничен | ключи истекают и удаляются")
                .leakTypes("")
                .combination("BoundedTtlCache, IdempotencyCacheTtl")
                .param("keySpace", 40000)
                .param("ttlSec", 30)
                .param("valueKiB", 8)
                .param("ttlSec", 30)
                .profile(GrowthProfile.constant())
                .load(70.0, 4.0)
                .seed(2258L)
                .mechanism(Benign.BoundedTtlCache::new)
                .mechanism(Benign.IdempotencyCacheTtl::new)
                .build();
    }
}
