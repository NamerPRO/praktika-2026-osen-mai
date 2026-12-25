package apps.benign;

import lab.appkit.App;
import lab.appkit.AppDefinition;
import lab.appkit.GrowthProfile;
import lab.appkit.mech.Benign;

/**
 * Периодическое изменение нагрузки без утечки (BENIGN_016)
 *
 * <p>Тип сценария: benign; класс: benign_load_change.
 * Домен памяти: heap.
 * Механизм: память не зависит от интенсивности запросов.</p>
 *
 * <p>Ожидаемое поведение: память колеблется, но тренд нулевой</p>
 * <p>Ожидаемые телеметрические признаки: G1: списание на периодичность, не утечка</p>
 *
 * <p>Авторская разметка сгенерирована tools/gen_apps.py; логика сценария задаётся исключительно составом механизмов и параметрами.</p>
 */
public final class Benign016 {
    public static void main(String[] args) {
        App.run(define());
    }

    public static AppDefinition define() {
        return AppDefinition.of("BENIGN_016", "benign", "benign_load_change")
                .description("Периодическое изменение нагрузки без утечки")
                .expected("память колеблется, но тренд нулевой")
                .expectedGrowthPattern("periodic")
                .expectedMemoryDomain("heap")
                .expectedDetection("G1: списание на периодичность, не утечка")
                .retentionMechanism("память не зависит от интенсивности запросов")
                .classificationRationale("аллокация и освобождение, память стабильна")
                .leakTypes("")
                .combination("single:LoadChangeNoLeak")
                .param("perRequestKiB", 64)
                .profile(GrowthProfile.periodic(0.7, 90))
                .load(50.0, 4.0)
                .seed(1272L)
                .mechanism(Benign.LoadChangeNoLeak::new)
                .build();
    }
}
