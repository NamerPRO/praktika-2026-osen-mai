package apps.benign;

import lab.appkit.App;
import lab.appkit.AppDefinition;
import lab.appkit.GrowthProfile;
import lab.appkit.mech.Benign;

/**
 * SoftReference-кэш освобождается под давлением (BENIGN_039)
 *
 * <p>Тип сценария: benign; класс: benign_reference.
 * Домен памяти: heap.
 * Механизм: SoftReference-кэш освобождается под давлением.</p>
 *
 * <p>Ожидаемое поведение: записи вычищаются при нехватке памяти</p>
 * <p>Ожидаемые телеметрические признаки: G1: стабильный уровень</p>
 *
 * <p>Авторская разметка сгенерирована tools/gen_apps.py; логика сценария задаётся исключительно составом механизмов и параметрами.</p>
 */
public final class Benign039 {
    public static void main(String[] args) {
        App.run(define());
    }

    public static AppDefinition define() {
        return AppDefinition.of("BENIGN_039", "benign", "benign_reference")
                .description("SoftReference-кэш освобождается под давлением")
                .expected("записи вычищаются при нехватке памяти")
                .expectedGrowthPattern("constant")
                .expectedMemoryDomain("heap")
                .expectedDetection("G1: стабильный уровень")
                .retentionMechanism("SoftReference-кэш освобождается под давлением")
                .classificationRationale("записи вычищаются, объём ограничен")
                .leakTypes("")
                .combination("single:SoftRefRelease")
                .param("valueKiB", 32)
                .profile(GrowthProfile.constant())
                .load(50.0, 4.0)
                .seed(1663L)
                .mechanism(Benign.SoftRefRelease::new)
                .build();
    }
}
