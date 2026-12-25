package apps.benign;

import lab.appkit.App;
import lab.appkit.AppDefinition;
import lab.appkit.GrowthProfile;
import lab.appkit.mech.Benign;

/**
 * Комбинация: слабые и мягкие ссылки (BENIGN_082)
 *
 * <p>Тип сценария: benign; класс: benign_reference.
 * Домен памяти: heap.
 * Механизм: слабые ссылки: объекты освобождаются сразу + SoftReference-кэш освобождается под давлением.</p>
 *
 * <p>Ожидаемое поведение: объекты освобождаются</p>
 * <p>Ожидаемые телеметрические признаки: стабильно</p>
 *
 * <p>Авторская разметка сгенерирована tools/gen_apps.py; логика сценария задаётся исключительно составом механизмов и параметрами.</p>
 */
public final class Benign082 {
    public static void main(String[] args) {
        App.run(define());
    }

    public static AppDefinition define() {
        return AppDefinition.of("BENIGN_082", "benign", "benign_reference")
                .description("Комбинация: слабые и мягкие ссылки")
                .expected("объекты освобождаются")
                .expectedGrowthPattern("constant")
                .expectedMemoryDomain("heap")
                .expectedDetection("стабильно")
                .retentionMechanism("слабые ссылки: объекты освобождаются сразу + SoftReference-кэш освобождается под давлением")
                .classificationRationale("собранные ссылки не удерживают память | записи вычищаются, объём ограничен")
                .leakTypes("")
                .combination("WeakRefUsage, SoftRefRelease")
                .param("valueKiB", 32)
                .param("valueKiB", 64)
                .profile(GrowthProfile.constant())
                .load(60.0, 4.0)
                .seed(2394L)
                .mechanism(Benign.WeakRefUsage::new)
                .mechanism(Benign.SoftRefRelease::new)
                .build();
    }
}
