package apps.benign;

import lab.appkit.App;
import lab.appkit.AppDefinition;
import lab.appkit.GrowthProfile;
import lab.appkit.mech.Benign;

/**
 * Генерация отчёта с освобождением (BENIGN_063)
 *
 * <p>Тип сценария: benign; класс: benign_spike_release.
 * Домен памяти: heap.
 * Механизм: генерация отчёта с освобождением промежуточных структур.</p>
 *
 * <p>Ожидаемое поведение: память возвращается после запроса</p>
 * <p>Ожидаемые телеметрические признаки: G1: пики без тренда</p>
 *
 * <p>Авторская разметка сгенерирована tools/gen_apps.py; логика сценария задаётся исключительно составом механизмов и параметрами.</p>
 */
public final class Benign063 {
    public static void main(String[] args) {
        App.run(define());
    }

    public static AppDefinition define() {
        return AppDefinition.of("BENIGN_063", "benign", "benign_spike_release")
                .description("Генерация отчёта с освобождением")
                .expected("память возвращается после запроса")
                .expectedGrowthPattern("spike_release")
                .expectedMemoryDomain("heap")
                .expectedDetection("G1: пики без тренда")
                .retentionMechanism("генерация отчёта с освобождением промежуточных структур")
                .classificationRationale("память возвращается после запроса")
                .leakTypes("")
                .combination("single:ReportGeneration")
                .param("rows", 5000)
                .profile(GrowthProfile.constant())
                .load(50.0, 4.0)
                .seed(2071L)
                .mechanism(Benign.ReportGeneration::new)
                .build();
    }
}
