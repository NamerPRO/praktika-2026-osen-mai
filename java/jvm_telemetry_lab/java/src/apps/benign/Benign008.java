package apps.benign;

import lab.appkit.App;
import lab.appkit.AppDefinition;
import lab.appkit.GrowthProfile;
import lab.appkit.mech.Benign;

/**
 * Малый LRU-кэш с крупными значениями (BENIGN_008)
 *
 * <p>Тип сценария: benign; класс: benign_bounded_cache.
 * Домен памяти: heap.
 * Механизм: LRU-кэш с вытеснением по maximumSize.</p>
 *
 * <p>Ожидаемое поведение: быстрое заполнение до ёмкости</p>
 * <p>Ожидаемые телеметрические признаки: G1: короткий рост, затем плато</p>
 *
 * <p>Авторская разметка сгенерирована tools/gen_apps.py; логика сценария задаётся исключительно составом механизмов и параметрами.</p>
 */
public final class Benign008 {
    public static void main(String[] args) {
        App.run(define());
    }

    public static AppDefinition define() {
        return AppDefinition.of("BENIGN_008", "benign", "benign_bounded_cache")
                .description("Малый LRU-кэш с крупными значениями")
                .expected("быстрое заполнение до ёмкости")
                .expectedGrowthPattern("fill_then_flat")
                .expectedMemoryDomain("heap")
                .expectedDetection("G1: короткий рост, затем плато")
                .retentionMechanism("LRU-кэш с вытеснением по maximumSize")
                .classificationRationale("размер ограничен, память стабилизируется")
                .leakTypes("")
                .combination("single:BoundedLruCache")
                .param("keySpace", 8000)
                .param("maxEntries", 1024)
                .param("valueKiB", 128)
                .profile(GrowthProfile.constant())
                .load(60.0, 4.0)
                .seed(1136L)
                .mechanism(Benign.BoundedLruCache::new)
                .build();
    }
}
