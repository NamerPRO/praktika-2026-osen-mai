package apps.benign;

import lab.appkit.App;
import lab.appkit.AppDefinition;
import lab.appkit.GrowthProfile;
import lab.appkit.mech.Benign;

/**
 * SoftReference-кэш с крупными значениями (BENIGN_040)
 *
 * <p>Тип сценария: benign; класс: benign_reference.
 * Домен памяти: heap.
 * Механизм: SoftReference-кэш освобождается под давлением.</p>
 *
 * <p>Ожидаемое поведение: записи освобождаются под давлением</p>
 * <p>Ожидаемые телеметрические признаки: стабильно</p>
 *
 * <p>Авторская разметка сгенерирована tools/gen_apps.py; логика сценария задаётся исключительно составом механизмов и параметрами.</p>
 */
public final class Benign040 {
    public static void main(String[] args) {
        App.run(define());
    }

    public static AppDefinition define() {
        return AppDefinition.of("BENIGN_040", "benign", "benign_reference")
                .description("SoftReference-кэш с крупными значениями")
                .expected("записи освобождаются под давлением")
                .expectedGrowthPattern("constant")
                .expectedMemoryDomain("heap")
                .expectedDetection("стабильно")
                .retentionMechanism("SoftReference-кэш освобождается под давлением")
                .classificationRationale("записи вычищаются, объём ограничен")
                .leakTypes("")
                .combination("single:SoftRefRelease")
                .param("valueKiB", 256)
                .profile(GrowthProfile.constant())
                .load(30.0, 4.0)
                .seed(1680L)
                .mechanism(Benign.SoftRefRelease::new)
                .build();
    }
}
