package apps.benign;

import lab.appkit.App;
import lab.appkit.AppDefinition;
import lab.appkit.GrowthProfile;
import lab.appkit.mech.Benign;

/**
 * Легитимный рост кэша до малой ёмкости (BENIGN_013)
 *
 * <p>Тип сценария: benign; класс: benign_bounded_cache.
 * Домен памяти: heap.
 * Механизм: кэш заполняется до проектной ёмкости и стабилизируется.</p>
 *
 * <p>Ожидаемое поведение: быстрый выход на плато</p>
 * <p>Ожидаемые телеметрические признаки: G1: ранний рост, затем плато</p>
 *
 * <p>Авторская разметка сгенерирована tools/gen_apps.py; логика сценария задаётся исключительно составом механизмов и параметрами.</p>
 */
public final class Benign013 {
    public static void main(String[] args) {
        App.run(define());
    }

    public static AppDefinition define() {
        return AppDefinition.of("BENIGN_013", "benign", "benign_bounded_cache")
                .description("Легитимный рост кэша до малой ёмкости")
                .expected("быстрый выход на плато")
                .expectedGrowthPattern("fill_then_flat")
                .expectedMemoryDomain("heap")
                .expectedDetection("G1: ранний рост, затем плато")
                .retentionMechanism("кэш заполняется до проектной ёмкости и стабилизируется")
                .classificationRationale("легитимный рост до плато, затем без роста")
                .leakTypes("")
                .combination("single:LegitCacheGrowthPlateau")
                .param("plateauEntries", 20000)
                .param("valueKiB", 8)
                .profile(GrowthProfile.constant())
                .load(60.0, 4.0)
                .seed(1221L)
                .mechanism(Benign.LegitCacheGrowthPlateau::new)
                .build();
    }
}
