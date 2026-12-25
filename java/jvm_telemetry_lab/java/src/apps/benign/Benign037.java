package apps.benign;

import lab.appkit.App;
import lab.appkit.AppDefinition;
import lab.appkit.GrowthProfile;
import lab.appkit.mech.Benign;

/**
 * Слабые ссылки: объекты освобождаются (BENIGN_037)
 *
 * <p>Тип сценария: benign; класс: benign_reference.
 * Домен памяти: heap.
 * Механизм: слабые ссылки: объекты освобождаются сразу.</p>
 *
 * <p>Ожидаемое поведение: собранные ссылки не удерживают память</p>
 * <p>Ожидаемые телеметрические признаки: G2: WeakReference без роста live set</p>
 *
 * <p>Авторская разметка сгенерирована tools/gen_apps.py; логика сценария задаётся исключительно составом механизмов и параметрами.</p>
 */
public final class Benign037 {
    public static void main(String[] args) {
        App.run(define());
    }

    public static AppDefinition define() {
        return AppDefinition.of("BENIGN_037", "benign", "benign_reference")
                .description("Слабые ссылки: объекты освобождаются")
                .expected("собранные ссылки не удерживают память")
                .expectedGrowthPattern("constant")
                .expectedMemoryDomain("heap")
                .expectedDetection("G2: WeakReference без роста live set")
                .retentionMechanism("слабые ссылки: объекты освобождаются сразу")
                .classificationRationale("собранные ссылки не удерживают память")
                .leakTypes("")
                .combination("single:WeakRefUsage")
                .param("valueKiB", 16)
                .profile(GrowthProfile.constant())
                .load(60.0, 4.0)
                .seed(1629L)
                .mechanism(Benign.WeakRefUsage::new)
                .build();
    }
}
