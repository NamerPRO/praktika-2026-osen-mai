package apps.benign;

import lab.appkit.App;
import lab.appkit.AppDefinition;
import lab.appkit.GrowthProfile;
import lab.appkit.mech.Benign;

/**
 * Комбинация: LRU + TTL + ограниченные метрики (BENIGN_094)
 *
 * <p>Тип сценария: benign; класс: benign_bounded_cache.
 * Домен памяти: heap.
 * Механизм: LRU-кэш с вытеснением по maximumSize + кэш с истечением записей по TTL + метрики с ограниченным набором значений тегов.</p>
 *
 * <p>Ожидаемое поведение: три ограниченные структуры</p>
 * <p>Ожидаемые телеметрические признаки: стабильно</p>
 *
 * <p>Авторская разметка сгенерирована tools/gen_apps.py; логика сценария задаётся исключительно составом механизмов и параметрами.</p>
 */
public final class Benign094 {
    public static void main(String[] args) {
        App.run(define());
    }

    public static AppDefinition define() {
        return AppDefinition.of("BENIGN_094", "benign", "benign_bounded_cache")
                .description("Комбинация: LRU + TTL + ограниченные метрики")
                .expected("три ограниченные структуры")
                .expectedGrowthPattern("fill_then_flat")
                .expectedMemoryDomain("heap")
                .expectedDetection("стабильно")
                .retentionMechanism("LRU-кэш с вытеснением по maximumSize + кэш с истечением записей по TTL + метрики с ограниченным набором значений тегов")
                .classificationRationale("размер ограничен, память стабилизируется | записи удаляются, объём ограничен | кардинальность ограничена")
                .leakTypes("")
                .combination("BoundedLruCache, BoundedTtlCache, MetricsBoundedTags")
                .param("keySpace", 20000)
                .param("maxEntries", 4096)
                .param("valueKiB", 16)
                .param("keySpace", 40000)
                .param("ttlSec", 30)
                .param("valueKiB", 8)
                .profile(GrowthProfile.constant())
                .load(70.0, 4.0)
                .seed(2598L)
                .mechanism(Benign.BoundedLruCache::new)
                .mechanism(Benign.BoundedTtlCache::new)
                .mechanism(Benign.MetricsBoundedTags::new)
                .build();
    }
}
