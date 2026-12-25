package apps.benign;

import lab.appkit.App;
import lab.appkit.AppDefinition;
import lab.appkit.GrowthProfile;
import lab.appkit.mech.Benign;

/**
 * Изменение нагрузки без утечки (BENIGN_015)
 *
 * <p>Тип сценария: benign; класс: benign_load_change.
 * Домен памяти: heap.
 * Механизм: память не зависит от интенсивности запросов.</p>
 *
 * <p>Ожидаемое поведение: память не зависит от RPS</p>
 * <p>Ожидаемые телеметрические признаки: G1: наклон ~0 при изменении нагрузки</p>
 *
 * <p>Авторская разметка сгенерирована tools/gen_apps.py; логика сценария задаётся исключительно составом механизмов и параметрами.</p>
 */
public final class Benign015 {
    public static void main(String[] args) {
        App.run(define());
    }

    public static AppDefinition define() {
        return AppDefinition.of("BENIGN_015", "benign", "benign_load_change")
                .description("Изменение нагрузки без утечки")
                .expected("память не зависит от RPS")
                .expectedGrowthPattern("constant")
                .expectedMemoryDomain("heap")
                .expectedDetection("G1: наклон ~0 при изменении нагрузки")
                .retentionMechanism("память не зависит от интенсивности запросов")
                .classificationRationale("аллокация и освобождение, память стабильна")
                .leakTypes("")
                .combination("single:LoadChangeNoLeak")
                .param("perRequestKiB", 8)
                .profile(GrowthProfile.step(0.5, 60))
                .load(60.0, 4.0)
                .seed(1255L)
                .mechanism(Benign.LoadChangeNoLeak::new)
                .build();
    }
}
