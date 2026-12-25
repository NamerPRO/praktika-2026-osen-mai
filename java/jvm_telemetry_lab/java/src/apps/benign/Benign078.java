package apps.benign;

import lab.appkit.App;
import lab.appkit.AppDefinition;
import lab.appkit.GrowthProfile;
import lab.appkit.mech.Benign;

/**
 * Комбинация: временный пик + генерация отчётов (BENIGN_078)
 *
 * <p>Тип сценария: benign; класс: benign_spike_release.
 * Домен памяти: heap.
 * Механизм: временный большой пик с последующим освобождением + генерация отчёта с освобождением промежуточных структур.</p>
 *
 * <p>Ожидаемое поведение: высокие пики с освобождением</p>
 * <p>Ожидаемые телеметрические признаки: устойчивость к пикам</p>
 *
 * <p>Авторская разметка сгенерирована tools/gen_apps.py; логика сценария задаётся исключительно составом механизмов и параметрами.</p>
 */
public final class Benign078 {
    public static void main(String[] args) {
        App.run(define());
    }

    public static AppDefinition define() {
        return AppDefinition.of("BENIGN_078", "benign", "benign_spike_release")
                .description("Комбинация: временный пик + генерация отчётов")
                .expected("высокие пики с освобождением")
                .expectedGrowthPattern("spike_release")
                .expectedMemoryDomain("heap")
                .expectedDetection("устойчивость к пикам")
                .retentionMechanism("временный большой пик с последующим освобождением + генерация отчёта с освобождением промежуточных структур")
                .classificationRationale("heap возвращается к базовому уровню | память возвращается после запроса")
                .leakTypes("")
                .combination("TempSpikeThenRelease, ReportGeneration")
                .param("cooldownSec", 30)
                .param("spikeMiB", 64)
                .param("rows", 10000)
                .profile(GrowthProfile.constant())
                .load(40.0, 4.0)
                .seed(2326L)
                .mechanism(Benign.TempSpikeThenRelease::new)
                .mechanism(Benign.ReportGeneration::new)
                .build();
    }
}
