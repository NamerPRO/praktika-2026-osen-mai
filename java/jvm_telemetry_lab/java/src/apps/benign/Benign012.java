package apps.benign;

import lab.appkit.App;
import lab.appkit.AppDefinition;
import lab.appkit.GrowthProfile;
import lab.appkit.mech.Benign;

/**
 * Легитимный рост кэша до проектного размера (BENIGN_012)
 *
 * <p>Тип сценария: benign; класс: benign_bounded_cache.
 * Домен памяти: heap.
 * Механизм: кэш заполняется до проектной ёмкости и стабилизируется.</p>
 *
 * <p>Ожидаемое поведение: рост до проектной ёмкости, затем остановка</p>
 * <p>Ожидаемые телеметрические признаки: проверка FPR: рост кэша не должен считаться утечкой</p>
 *
 * <p>Авторская разметка сгенерирована tools/gen_apps.py; логика сценария задаётся исключительно составом механизмов и параметрами.</p>
 */
public final class Benign012 {
    public static void main(String[] args) {
        App.run(define());
    }

    public static AppDefinition define() {
        return AppDefinition.of("BENIGN_012", "benign", "benign_bounded_cache")
                .description("Легитимный рост кэша до проектного размера")
                .expected("рост до проектной ёмкости, затем остановка")
                .expectedGrowthPattern("fill_then_flat")
                .expectedMemoryDomain("heap")
                .expectedDetection("проверка FPR: рост кэша не должен считаться утечкой")
                .retentionMechanism("кэш заполняется до проектной ёмкости и стабилизируется")
                .classificationRationale("легитимный рост до плато, затем без роста")
                .leakTypes("")
                .combination("single:LegitCacheGrowthPlateau")
                .param("plateauEntries", 60000)
                .param("valueKiB", 4)
                .profile(GrowthProfile.constant())
                .load(80.0, 4.0)
                .seed(1204L)
                .mechanism(Benign.LegitCacheGrowthPlateau::new)
                .build();
    }
}
