package apps.benign;

import lab.appkit.App;
import lab.appkit.AppDefinition;
import lab.appkit.GrowthProfile;
import lab.appkit.mech.Benign;

/**
 * Кэш с длинным TTL 120 с (BENIGN_011)
 *
 * <p>Тип сценария: benign; класс: benign_bounded_cache.
 * Домен памяти: heap.
 * Механизм: кэш с истечением записей по TTL.</p>
 *
 * <p>Ожидаемое поведение: медленное заполнение с последующей стабилизацией</p>
 * <p>Ожидаемые телеметрические признаки: G1: медленный рост, затем плато</p>
 *
 * <p>Авторская разметка сгенерирована tools/gen_apps.py; логика сценария задаётся исключительно составом механизмов и параметрами.</p>
 */
public final class Benign011 {
    public static void main(String[] args) {
        App.run(define());
    }

    public static AppDefinition define() {
        return AppDefinition.of("BENIGN_011", "benign", "benign_bounded_cache")
                .description("Кэш с длинным TTL 120 с")
                .expected("медленное заполнение с последующей стабилизацией")
                .expectedGrowthPattern("fill_then_flat")
                .expectedMemoryDomain("heap")
                .expectedDetection("G1: медленный рост, затем плато")
                .retentionMechanism("кэш с истечением записей по TTL")
                .classificationRationale("записи удаляются, объём ограничен")
                .leakTypes("")
                .combination("single:BoundedTtlCache")
                .param("keySpace", 100000)
                .param("ttlSec", 120)
                .param("valueKiB", 8)
                .profile(GrowthProfile.constant())
                .load(40.0, 4.0)
                .seed(1187L)
                .mechanism(Benign.BoundedTtlCache::new)
                .build();
    }
}
