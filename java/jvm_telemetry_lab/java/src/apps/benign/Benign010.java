package apps.benign;

import lab.appkit.App;
import lab.appkit.AppDefinition;
import lab.appkit.GrowthProfile;
import lab.appkit.mech.Benign;

/**
 * Кэш с TTL 60 с (BENIGN_010)
 *
 * <p>Тип сценария: benign; класс: benign_bounded_cache.
 * Домен памяти: heap.
 * Механизм: кэш с истечением записей по TTL.</p>
 *
 * <p>Ожидаемое поведение: стабильный объём с периодической очисткой</p>
 * <p>Ожидаемые телеметрические признаки: G1: плато после заполнения</p>
 *
 * <p>Авторская разметка сгенерирована tools/gen_apps.py; логика сценария задаётся исключительно составом механизмов и параметрами.</p>
 */
public final class Benign010 {
    public static void main(String[] args) {
        App.run(define());
    }

    public static AppDefinition define() {
        return AppDefinition.of("BENIGN_010", "benign", "benign_bounded_cache")
                .description("Кэш с TTL 60 с")
                .expected("стабильный объём с периодической очисткой")
                .expectedGrowthPattern("fill_then_flat")
                .expectedMemoryDomain("heap")
                .expectedDetection("G1: плато после заполнения")
                .retentionMechanism("кэш с истечением записей по TTL")
                .classificationRationale("записи удаляются, объём ограничен")
                .leakTypes("")
                .combination("single:BoundedTtlCache")
                .param("keySpace", 50000)
                .param("ttlSec", 60)
                .param("valueKiB", 16)
                .profile(GrowthProfile.constant())
                .load(50.0, 4.0)
                .seed(1170L)
                .mechanism(Benign.BoundedTtlCache::new)
                .build();
    }
}
