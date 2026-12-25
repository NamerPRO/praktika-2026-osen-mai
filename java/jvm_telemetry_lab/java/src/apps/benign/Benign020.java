package apps.benign;

import lab.appkit.App;
import lab.appkit.AppDefinition;
import lab.appkit.GrowthProfile;
import lab.appkit.mech.Benign;

/**
 * Временный пик heap с освобождением (BENIGN_020)
 *
 * <p>Тип сценария: benign; класс: benign_spike_release.
 * Домен памяти: heap.
 * Механизм: временный большой пик с последующим освобождением.</p>
 *
 * <p>Ожидаемое поведение: heap возвращается к базовому уровню</p>
 * <p>Ожидаемые телеметрические признаки: Warmup/G1: пик не должен трактоваться как тренд</p>
 *
 * <p>Авторская разметка сгенерирована tools/gen_apps.py; логика сценария задаётся исключительно составом механизмов и параметрами.</p>
 */
public final class Benign020 {
    public static void main(String[] args) {
        App.run(define());
    }

    public static AppDefinition define() {
        return AppDefinition.of("BENIGN_020", "benign", "benign_spike_release")
                .description("Временный пик heap с освобождением")
                .expected("heap возвращается к базовому уровню")
                .expectedGrowthPattern("spike_release")
                .expectedMemoryDomain("heap")
                .expectedDetection("Warmup/G1: пик не должен трактоваться как тренд")
                .retentionMechanism("временный большой пик с последующим освобождением")
                .classificationRationale("heap возвращается к базовому уровню")
                .leakTypes("")
                .combination("single:TempSpikeThenRelease")
                .param("cooldownSec", 20)
                .param("spikeMiB", 64)
                .profile(GrowthProfile.constant())
                .load(40.0, 4.0)
                .seed(1340L)
                .mechanism(Benign.TempSpikeThenRelease::new)
                .build();
    }
}
