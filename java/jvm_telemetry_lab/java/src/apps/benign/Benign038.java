package apps.benign;

import lab.appkit.App;
import lab.appkit.AppDefinition;
import lab.appkit.GrowthProfile;
import lab.appkit.mech.Benign;

/**
 * Слабые ссылки с крупными объектами (BENIGN_038)
 *
 * <p>Тип сценария: benign; класс: benign_reference.
 * Домен памяти: heap.
 * Механизм: слабые ссылки: объекты освобождаются сразу.</p>
 *
 * <p>Ожидаемое поведение: объекты быстро собираются</p>
 * <p>Ожидаемые телеметрические признаки: стабильно</p>
 *
 * <p>Авторская разметка сгенерирована tools/gen_apps.py; логика сценария задаётся исключительно составом механизмов и параметрами.</p>
 */
public final class Benign038 {
    public static void main(String[] args) {
        App.run(define());
    }

    public static AppDefinition define() {
        return AppDefinition.of("BENIGN_038", "benign", "benign_reference")
                .description("Слабые ссылки с крупными объектами")
                .expected("объекты быстро собираются")
                .expectedGrowthPattern("constant")
                .expectedMemoryDomain("heap")
                .expectedDetection("стабильно")
                .retentionMechanism("слабые ссылки: объекты освобождаются сразу")
                .classificationRationale("собранные ссылки не удерживают память")
                .leakTypes("")
                .combination("single:WeakRefUsage")
                .param("valueKiB", 128)
                .profile(GrowthProfile.constant())
                .load(40.0, 4.0)
                .seed(1646L)
                .mechanism(Benign.WeakRefUsage::new)
                .build();
    }
}
