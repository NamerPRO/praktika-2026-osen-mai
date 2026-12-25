package apps.benign;

import lab.appkit.App;
import lab.appkit.AppDefinition;
import lab.appkit.GrowthProfile;
import lab.appkit.mech.Benign;

/**
 * Периодический рабочий набор 16 МиБ (BENIGN_017)
 *
 * <p>Тип сценария: benign; класс: benign_periodic.
 * Домен памяти: heap.
 * Механизм: периодический рабочий набор: окно берётся и освобождается.</p>
 *
 * <p>Ожидаемое поведение: пилообразный профиль с освобождением окна</p>
 * <p>Ожидаемые телеметрические признаки: G1: периодичность без устойчивого тренда</p>
 *
 * <p>Авторская разметка сгенерирована tools/gen_apps.py; логика сценария задаётся исключительно составом механизмов и параметрами.</p>
 */
public final class Benign017 {
    public static void main(String[] args) {
        App.run(define());
    }

    public static AppDefinition define() {
        return AppDefinition.of("BENIGN_017", "benign", "benign_periodic")
                .description("Периодический рабочий набор 16 МиБ")
                .expected("пилообразный профиль с освобождением окна")
                .expectedGrowthPattern("periodic")
                .expectedMemoryDomain("heap")
                .expectedDetection("G1: периодичность без устойчивого тренда")
                .retentionMechanism("периодический рабочий набор: окно берётся и освобождается")
                .classificationRationale("пилообразный профиль без накопления")
                .leakTypes("")
                .combination("single:PeriodicWorkingSet")
                .param("periodSec", 15)
                .param("windowMiB", 16)
                .profile(GrowthProfile.constant())
                .load(50.0, 4.0)
                .seed(1289L)
                .mechanism(Benign.PeriodicWorkingSet::new)
                .build();
    }
}
