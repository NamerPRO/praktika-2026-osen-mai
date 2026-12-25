package apps.benign;

import lab.appkit.App;
import lab.appkit.AppDefinition;
import lab.appkit.GrowthProfile;
import lab.appkit.mech.Benign;

/**
 * Крупный отчёт с освобождением (BENIGN_064)
 *
 * <p>Тип сценария: benign; класс: benign_spike_release.
 * Домен памяти: heap.
 * Механизм: генерация отчёта с освобождением промежуточных структур.</p>
 *
 * <p>Ожидаемое поведение: большие пики, полное освобождение</p>
 * <p>Ожидаемые телеметрические признаки: устойчивость к пикам</p>
 *
 * <p>Авторская разметка сгенерирована tools/gen_apps.py; логика сценария задаётся исключительно составом механизмов и параметрами.</p>
 */
public final class Benign064 {
    public static void main(String[] args) {
        App.run(define());
    }

    public static AppDefinition define() {
        return AppDefinition.of("BENIGN_064", "benign", "benign_spike_release")
                .description("Крупный отчёт с освобождением")
                .expected("большие пики, полное освобождение")
                .expectedGrowthPattern("spike_release")
                .expectedMemoryDomain("heap")
                .expectedDetection("устойчивость к пикам")
                .retentionMechanism("генерация отчёта с освобождением промежуточных структур")
                .classificationRationale("память возвращается после запроса")
                .leakTypes("")
                .combination("single:ReportGeneration")
                .param("rows", 50000)
                .profile(GrowthProfile.constant())
                .load(30.0, 4.0)
                .seed(2088L)
                .mechanism(Benign.ReportGeneration::new)
                .build();
    }
}
