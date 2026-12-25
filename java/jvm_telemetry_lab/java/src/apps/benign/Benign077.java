package apps.benign;

import lab.appkit.App;
import lab.appkit.AppDefinition;
import lab.appkit.GrowthProfile;
import lab.appkit.mech.Benign;

/**
 * Комбинация: периодический набор + аллокационный churn (BENIGN_077)
 *
 * <p>Тип сценария: benign; класс: benign_periodic.
 * Домен памяти: heap.
 * Механизм: периодический рабочий набор: окно берётся и освобождается + циклы интенсивных аллокаций с молодыми объектами.</p>
 *
 * <p>Ожидаемое поведение: периодические пики с освобождением</p>
 * <p>Ожидаемые телеметрические признаки: G1: периодичность без тренда</p>
 *
 * <p>Авторская разметка сгенерирована tools/gen_apps.py; логика сценария задаётся исключительно составом механизмов и параметрами.</p>
 */
public final class Benign077 {
    public static void main(String[] args) {
        App.run(define());
    }

    public static AppDefinition define() {
        return AppDefinition.of("BENIGN_077", "benign", "benign_periodic")
                .description("Комбинация: периодический набор + аллокационный churn")
                .expected("периодические пики с освобождением")
                .expectedGrowthPattern("periodic")
                .expectedMemoryDomain("heap")
                .expectedDetection("G1: периодичность без тренда")
                .retentionMechanism("периодический рабочий набор: окно берётся и освобождается + циклы интенсивных аллокаций с молодыми объектами")
                .classificationRationale("пилообразный профиль без накопления | высокий темп аллокаций, но не рост live set")
                .leakTypes("")
                .combination("PeriodicWorkingSet, AllocationChurn")
                .param("periodSec", 20)
                .param("windowMiB", 16)
                .param("objectBytes", 1024)
                .param("objects", 500)
                .profile(GrowthProfile.constant())
                .load(60.0, 4.0)
                .seed(2309L)
                .mechanism(Benign.PeriodicWorkingSet::new)
                .mechanism(Benign.AllocationChurn::new)
                .build();
    }
}
