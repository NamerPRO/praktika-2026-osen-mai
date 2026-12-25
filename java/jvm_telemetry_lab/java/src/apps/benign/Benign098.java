package apps.benign;

import lab.appkit.App;
import lab.appkit.AppDefinition;
import lab.appkit.GrowthProfile;
import lab.appkit.mech.Benign;

/**
 * Комбинация: пики + слабые и мягкие ссылки (BENIGN_098)
 *
 * <p>Тип сценария: benign; класс: benign_spike_release.
 * Домен памяти: heap.
 * Механизм: временный большой пик с последующим освобождением + слабые ссылки: объекты освобождаются сразу + SoftReference-кэш освобождается под давлением.</p>
 *
 * <p>Ожидаемое поведение: пики с освобождением, ссылки чистятся</p>
 * <p>Ожидаемые телеметрические признаки: стабильно</p>
 *
 * <p>Авторская разметка сгенерирована tools/gen_apps.py; логика сценария задаётся исключительно составом механизмов и параметрами.</p>
 */
public final class Benign098 {
    public static void main(String[] args) {
        App.run(define());
    }

    public static AppDefinition define() {
        return AppDefinition.of("BENIGN_098", "benign", "benign_spike_release")
                .description("Комбинация: пики + слабые и мягкие ссылки")
                .expected("пики с освобождением, ссылки чистятся")
                .expectedGrowthPattern("spike_release")
                .expectedMemoryDomain("heap")
                .expectedDetection("стабильно")
                .retentionMechanism("временный большой пик с последующим освобождением + слабые ссылки: объекты освобождаются сразу + SoftReference-кэш освобождается под давлением")
                .classificationRationale("heap возвращается к базовому уровню | собранные ссылки не удерживают память | записи вычищаются, объём ограничен")
                .leakTypes("")
                .combination("TempSpikeThenRelease, WeakRefUsage, SoftRefRelease")
                .param("cooldownSec", 30)
                .param("spikeMiB", 48)
                .param("valueKiB", 32)
                .param("valueKiB", 64)
                .profile(GrowthProfile.constant())
                .load(50.0, 4.0)
                .seed(2666L)
                .mechanism(Benign.TempSpikeThenRelease::new)
                .mechanism(Benign.WeakRefUsage::new)
                .mechanism(Benign.SoftRefRelease::new)
                .build();
    }
}
