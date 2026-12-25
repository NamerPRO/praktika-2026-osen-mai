package apps.benign;

import lab.appkit.App;
import lab.appkit.AppDefinition;
import lab.appkit.GrowthProfile;
import lab.appkit.mech.Benign;

/**
 * Кэш с TTL 10 с: записи быстро истекают (BENIGN_009)
 *
 * <p>Тип сценария: benign; класс: benign_bounded_cache.
 * Домен памяти: heap.
 * Механизм: кэш с истечением записей по TTL.</p>
 *
 * <p>Ожидаемое поведение: объём колеблется вокруг уровня, память ограничена</p>
 * <p>Ожидаемые телеметрические признаки: G1: стабильный уровень с колебаниями</p>
 *
 * <p>Авторская разметка сгенерирована tools/gen_apps.py; логика сценария задаётся исключительно составом механизмов и параметрами.</p>
 */
public final class Benign009 {
    public static void main(String[] args) {
        App.run(define());
    }

    public static AppDefinition define() {
        return AppDefinition.of("BENIGN_009", "benign", "benign_bounded_cache")
                .description("Кэш с TTL 10 с: записи быстро истекают")
                .expected("объём колеблется вокруг уровня, память ограничена")
                .expectedGrowthPattern("fill_then_flat")
                .expectedMemoryDomain("heap")
                .expectedDetection("G1: стабильный уровень с колебаниями")
                .retentionMechanism("кэш с истечением записей по TTL")
                .classificationRationale("записи удаляются, объём ограничен")
                .leakTypes("")
                .combination("single:BoundedTtlCache")
                .param("keySpace", 20000)
                .param("ttlSec", 10)
                .param("valueKiB", 32)
                .profile(GrowthProfile.constant())
                .load(60.0, 4.0)
                .seed(1153L)
                .mechanism(Benign.BoundedTtlCache::new)
                .build();
    }
}
