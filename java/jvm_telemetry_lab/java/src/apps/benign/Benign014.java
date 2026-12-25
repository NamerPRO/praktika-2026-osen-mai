package apps.benign;

import lab.appkit.App;
import lab.appkit.AppDefinition;
import lab.appkit.GrowthProfile;
import lab.appkit.mech.Benign;

/**
 * Легитимный рост кэша до большой ёмкости (BENIGN_014)
 *
 * <p>Тип сценария: benign; класс: benign_bounded_cache.
 * Домен памяти: heap.
 * Механизм: кэш заполняется до проектной ёмкости и стабилизируется.</p>
 *
 * <p>Ожидаемое поведение: долгий рост до плато</p>
 * <p>Ожидаемые телеметрические признаки: G1: длинный рост, затем плато — важно не путать с утечкой</p>
 *
 * <p>Авторская разметка сгенерирована tools/gen_apps.py; логика сценария задаётся исключительно составом механизмов и параметрами.</p>
 */
public final class Benign014 {
    public static void main(String[] args) {
        App.run(define());
    }

    public static AppDefinition define() {
        return AppDefinition.of("BENIGN_014", "benign", "benign_bounded_cache")
                .description("Легитимный рост кэша до большой ёмкости")
                .expected("долгий рост до плато")
                .expectedGrowthPattern("fill_then_flat")
                .expectedMemoryDomain("heap")
                .expectedDetection("G1: длинный рост, затем плато — важно не путать с утечкой")
                .retentionMechanism("кэш заполняется до проектной ёмкости и стабилизируется")
                .classificationRationale("легитимный рост до плато, затем без роста")
                .leakTypes("")
                .combination("single:LegitCacheGrowthPlateau")
                .param("plateauEntries", 25000)
                .param("valueKiB", 4)
                .profile(GrowthProfile.constant())
                .load(70.0, 4.0)
                .seed(1238L)
                .mechanism(Benign.LegitCacheGrowthPlateau::new)
                .build();
    }
}
