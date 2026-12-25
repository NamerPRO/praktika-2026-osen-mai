package apps.leak;

import lab.appkit.App;
import lab.appkit.AppDefinition;
import lab.appkit.GrowthProfile;
import lab.appkit.mech.Leaks;

/**
 * ByteArrayOutputStream Growth с крупными чанками (LEAK_078)
 *
 * <p>Тип сценария: leak; класс: unbounded_growth.
 * Домен памяти: heap.
 * Механизм: ByteArrayOutputStream только дописывается.</p>
 *
 * <p>Ожидаемое поведение: быстрый рост внутреннего буфера</p>
 * <p>Ожидаемые телеметрические признаки: G1: крутой рост</p>
 *
 * <p>Авторская разметка сгенерирована tools/gen_apps.py; логика сценария задаётся исключительно составом механизмов и параметрами.</p>
 */
public final class Leak078 {
    public static void main(String[] args) {
        App.run(define());
    }

    public static AppDefinition define() {
        return AppDefinition.of("LEAK_078", "leak", "unbounded_growth")
                .description("ByteArrayOutputStream Growth с крупными чанками")
                .expected("быстрый рост внутреннего буфера")
                .expectedGrowthPattern("linear")
                .expectedMemoryDomain("heap")
                .expectedDetection("G1: крутой рост")
                .retentionMechanism("ByteArrayOutputStream только дописывается")
                .classificationRationale("буфер потока растёт без reset()")
                .leakTypes("Stream Growth")
                .combination("single:ByteArrayOutputStreamGrowth")
                .param("chunkKiB", 256)
                .profile(GrowthProfile.constant())
                .load(30.0, 4.0)
                .seed(1326L)
                .mechanism(Leaks.ByteArrayOutputStreamGrowth::new)
                .build();
    }
}
