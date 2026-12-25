package apps.benign;

import lab.appkit.App;
import lab.appkit.AppDefinition;
import lab.appkit.GrowthProfile;
import lab.appkit.mech.Benign;

/**
 * Частые небольшие пики (BENIGN_022)
 *
 * <p>Тип сценария: benign; класс: benign_spike_release.
 * Домен памяти: heap.
 * Механизм: временный большой пик с последующим освобождением.</p>
 *
 * <p>Ожидаемое поведение: частые колебания с освобождением</p>
 * <p>Ожидаемые телеметрические признаки: G1: колебания без тренда</p>
 *
 * <p>Авторская разметка сгенерирована tools/gen_apps.py; логика сценария задаётся исключительно составом механизмов и параметрами.</p>
 */
public final class Benign022 {
    public static void main(String[] args) {
        App.run(define());
    }

    public static AppDefinition define() {
        return AppDefinition.of("BENIGN_022", "benign", "benign_spike_release")
                .description("Частые небольшие пики")
                .expected("частые колебания с освобождением")
                .expectedGrowthPattern("spike_release")
                .expectedMemoryDomain("heap")
                .expectedDetection("G1: колебания без тренда")
                .retentionMechanism("временный большой пик с последующим освобождением")
                .classificationRationale("heap возвращается к базовому уровню")
                .leakTypes("")
                .combination("single:TempSpikeThenRelease")
                .param("cooldownSec", 10)
                .param("spikeMiB", 32)
                .profile(GrowthProfile.constant())
                .load(50.0, 4.0)
                .seed(1374L)
                .mechanism(Benign.TempSpikeThenRelease::new)
                .build();
    }
}
