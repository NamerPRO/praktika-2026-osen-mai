package apps.benign;

import lab.appkit.App;
import lab.appkit.AppDefinition;
import lab.appkit.GrowthProfile;
import lab.appkit.mech.Benign;

/**
 * Крупный периодический рабочий набор (BENIGN_018)
 *
 * <p>Тип сценария: benign; класс: benign_periodic.
 * Домен памяти: heap.
 * Механизм: периодический рабочий набор: окно берётся и освобождается.</p>
 *
 * <p>Ожидаемое поведение: высокие пики с полным освобождением</p>
 * <p>Ожидаемые телеметрические признаки: Warmup: пики не должны давать REPEATED_LOADING_BURSTS</p>
 *
 * <p>Авторская разметка сгенерирована tools/gen_apps.py; логика сценария задаётся исключительно составом механизмов и параметрами.</p>
 */
public final class Benign018 {
    public static void main(String[] args) {
        App.run(define());
    }

    public static AppDefinition define() {
        return AppDefinition.of("BENIGN_018", "benign", "benign_periodic")
                .description("Крупный периодический рабочий набор")
                .expected("высокие пики с полным освобождением")
                .expectedGrowthPattern("periodic")
                .expectedMemoryDomain("heap")
                .expectedDetection("Warmup: пики не должны давать REPEATED_LOADING_BURSTS")
                .retentionMechanism("периодический рабочий набор: окно берётся и освобождается")
                .classificationRationale("пилообразный профиль без накопления")
                .leakTypes("")
                .combination("single:PeriodicWorkingSet")
                .param("periodSec", 30)
                .param("windowMiB", 64)
                .profile(GrowthProfile.constant())
                .load(40.0, 4.0)
                .seed(1306L)
                .mechanism(Benign.PeriodicWorkingSet::new)
                .build();
    }
}
