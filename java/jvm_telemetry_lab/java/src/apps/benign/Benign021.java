package apps.benign;

import lab.appkit.App;
import lab.appkit.AppDefinition;
import lab.appkit.GrowthProfile;
import lab.appkit.mech.Benign;

/**
 * Крупный временный пик (BENIGN_021)
 *
 * <p>Тип сценария: benign; класс: benign_spike_release.
 * Домен памяти: heap.
 * Механизм: временный большой пик с последующим освобождением.</p>
 *
 * <p>Ожидаемое поведение: сильные пики с полным освобождением</p>
 * <p>Ожидаемые телеметрические признаки: робustность к пикам</p>
 *
 * <p>Авторская разметка сгенерирована tools/gen_apps.py; логика сценария задаётся исключительно составом механизмов и параметрами.</p>
 */
public final class Benign021 {
    public static void main(String[] args) {
        App.run(define());
    }

    public static AppDefinition define() {
        return AppDefinition.of("BENIGN_021", "benign", "benign_spike_release")
                .description("Крупный временный пик")
                .expected("сильные пики с полным освобождением")
                .expectedGrowthPattern("spike_release")
                .expectedMemoryDomain("heap")
                .expectedDetection("робustность к пикам")
                .retentionMechanism("временный большой пик с последующим освобождением")
                .classificationRationale("heap возвращается к базовому уровню")
                .leakTypes("")
                .combination("single:TempSpikeThenRelease")
                .param("cooldownSec", 45)
                .param("spikeMiB", 128)
                .profile(GrowthProfile.constant())
                .load(30.0, 4.0)
                .seed(1357L)
                .mechanism(Benign.TempSpikeThenRelease::new)
                .build();
    }
}
