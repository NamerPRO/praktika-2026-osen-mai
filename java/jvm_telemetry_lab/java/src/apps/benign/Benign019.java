package apps.benign;

import lab.appkit.App;
import lab.appkit.AppDefinition;
import lab.appkit.GrowthProfile;
import lab.appkit.mech.Benign;

/**
 * Редкий периодический рабочий набор (BENIGN_019)
 *
 * <p>Тип сценария: benign; класс: benign_periodic.
 * Домен памяти: heap.
 * Механизм: периодический рабочий набор: окно берётся и освобождается.</p>
 *
 * <p>Ожидаемое поведение: длинный период, чёткая пилообразность</p>
 * <p>Ожидаемые телеметрические признаки: G1: периодичность</p>
 *
 * <p>Авторская разметка сгенерирована tools/gen_apps.py; логика сценария задаётся исключительно составом механизмов и параметрами.</p>
 */
public final class Benign019 {
    public static void main(String[] args) {
        App.run(define());
    }

    public static AppDefinition define() {
        return AppDefinition.of("BENIGN_019", "benign", "benign_periodic")
                .description("Редкий периодический рабочий набор")
                .expected("длинный период, чёткая пилообразность")
                .expectedGrowthPattern("periodic")
                .expectedMemoryDomain("heap")
                .expectedDetection("G1: периодичность")
                .retentionMechanism("периодический рабочий набор: окно берётся и освобождается")
                .classificationRationale("пилообразный профиль без накопления")
                .leakTypes("")
                .combination("single:PeriodicWorkingSet")
                .param("periodSec", 60)
                .param("windowMiB", 32)
                .profile(GrowthProfile.constant())
                .load(40.0, 4.0)
                .seed(1323L)
                .mechanism(Benign.PeriodicWorkingSet::new)
                .build();
    }
}
