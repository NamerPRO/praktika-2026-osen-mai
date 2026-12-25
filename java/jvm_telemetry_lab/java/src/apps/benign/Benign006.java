package apps.benign;

import lab.appkit.App;
import lab.appkit.AppDefinition;
import lab.appkit.GrowthProfile;
import lab.appkit.mech.Benign;

/**
 * Ограниченный LRU-кэш: заполнение до ёмкости и стабилизация (BENIGN_006)
 *
 * <p>Тип сценария: benign; класс: benign_bounded_cache.
 * Домен памяти: heap.
 * Механизм: LRU-кэш с вытеснением по maximumSize.</p>
 *
 * <p>Ожидаемое поведение: рост до плато проектной ёмкости, затем без роста</p>
 * <p>Ожидаемые телеметрические признаки: G1: рост в начале, затем плато; не утечка</p>
 *
 * <p>Авторская разметка сгенерирована tools/gen_apps.py; логика сценария задаётся исключительно составом механизмов и параметрами.</p>
 */
public final class Benign006 {
    public static void main(String[] args) {
        App.run(define());
    }

    public static AppDefinition define() {
        return AppDefinition.of("BENIGN_006", "benign", "benign_bounded_cache")
                .description("Ограниченный LRU-кэш: заполнение до ёмкости и стабилизация")
                .expected("рост до плато проектной ёмкости, затем без роста")
                .expectedGrowthPattern("fill_then_flat")
                .expectedMemoryDomain("heap")
                .expectedDetection("G1: рост в начале, затем плато; не утечка")
                .retentionMechanism("LRU-кэш с вытеснением по maximumSize")
                .classificationRationale("размер ограничен, память стабилизируется")
                .leakTypes("")
                .combination("single:BoundedLruCache")
                .param("keySpace", 20000)
                .param("maxEntries", 4096)
                .param("valueKiB", 32)
                .profile(GrowthProfile.constant())
                .load(60.0, 4.0)
                .seed(1102L)
                .mechanism(Benign.BoundedLruCache::new)
                .build();
    }
}
