package apps.benign;

import lab.appkit.App;
import lab.appkit.AppDefinition;
import lab.appkit.GrowthProfile;
import lab.appkit.mech.Benign;

/**
 * Большой LRU-кэш с длительным заполнением (BENIGN_007)
 *
 * <p>Тип сценария: benign; класс: benign_bounded_cache.
 * Домен памяти: heap.
 * Механизм: LRU-кэш с вытеснением по maximumSize.</p>
 *
 * <p>Ожидаемое поведение: долгий период заполнения, затем стабилизация</p>
 * <p>Ожидаемые телеметрические признаки: G1: ранний рост, позднее плато</p>
 *
 * <p>Авторская разметка сгенерирована tools/gen_apps.py; логика сценария задаётся исключительно составом механизмов и параметрами.</p>
 */
public final class Benign007 {
    public static void main(String[] args) {
        App.run(define());
    }

    public static AppDefinition define() {
        return AppDefinition.of("BENIGN_007", "benign", "benign_bounded_cache")
                .description("Большой LRU-кэш с длительным заполнением")
                .expected("долгий период заполнения, затем стабилизация")
                .expectedGrowthPattern("fill_then_flat")
                .expectedMemoryDomain("heap")
                .expectedDetection("G1: ранний рост, позднее плато")
                .retentionMechanism("LRU-кэш с вытеснением по maximumSize")
                .classificationRationale("размер ограничен, память стабилизируется")
                .leakTypes("")
                .combination("single:BoundedLruCache")
                .param("keySpace", 50000)
                .param("maxEntries", 16384)
                .param("valueKiB", 16)
                .profile(GrowthProfile.constant())
                .load(50.0, 4.0)
                .seed(1119L)
                .mechanism(Benign.BoundedLruCache::new)
                .build();
    }
}
