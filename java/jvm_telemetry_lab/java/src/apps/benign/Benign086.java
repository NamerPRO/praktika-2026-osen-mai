package apps.benign;

import lab.appkit.App;
import lab.appkit.AppDefinition;
import lab.appkit.GrowthProfile;
import lab.appkit.mech.Benign;

/**
 * Комбинация: TTL-кэш + ограниченные метрики (BENIGN_086)
 *
 * <p>Тип сценария: benign; класс: benign_bounded_cache.
 * Домен памяти: heap.
 * Механизм: кэш с истечением записей по TTL + метрики с ограниченным набором значений тегов.</p>
 *
 * <p>Ожидаемое поведение: ограниченные структуры</p>
 * <p>Ожидаемые телеметрические признаки: стабильно</p>
 *
 * <p>Авторская разметка сгенерирована tools/gen_apps.py; логика сценария задаётся исключительно составом механизмов и параметрами.</p>
 */
public final class Benign086 {
    public static void main(String[] args) {
        App.run(define());
    }

    public static AppDefinition define() {
        return AppDefinition.of("BENIGN_086", "benign", "benign_bounded_cache")
                .description("Комбинация: TTL-кэш + ограниченные метрики")
                .expected("ограниченные структуры")
                .expectedGrowthPattern("constant")
                .expectedMemoryDomain("heap")
                .expectedDetection("стабильно")
                .retentionMechanism("кэш с истечением записей по TTL + метрики с ограниченным набором значений тегов")
                .classificationRationale("записи удаляются, объём ограничен | кардинальность ограничена")
                .leakTypes("")
                .combination("BoundedTtlCache, MetricsBoundedTags")
                .param("keySpace", 40000)
                .param("ttlSec", 30)
                .param("valueKiB", 16)
                .profile(GrowthProfile.constant())
                .load(70.0, 4.0)
                .seed(2462L)
                .mechanism(Benign.BoundedTtlCache::new)
                .mechanism(Benign.MetricsBoundedTags::new)
                .build();
    }
}
