package apps.leak;

import lab.appkit.App;
import lab.appkit.AppDefinition;
import lab.appkit.GrowthProfile;
import lab.appkit.mech.Leaks;

/**
 * ByteArrayOutputStream Growth: поток только дописывается (LEAK_077)
 *
 * <p>Тип сценария: leak; класс: unbounded_growth.
 * Домен памяти: heap.
 * Механизм: ByteArrayOutputStream только дописывается.</p>
 *
 * <p>Ожидаемое поведение: буфер внутри потока растёт без reset()</p>
 * <p>Ожидаемые телеметрические признаки: G2: кандидат — byte[] внутреннего буфера</p>
 *
 * <p>Авторская разметка сгенерирована tools/gen_apps.py; логика сценария задаётся исключительно составом механизмов и параметрами.</p>
 */
public final class Leak077 {
    public static void main(String[] args) {
        App.run(define());
    }

    public static AppDefinition define() {
        return AppDefinition.of("LEAK_077", "leak", "unbounded_growth")
                .description("ByteArrayOutputStream Growth: поток только дописывается")
                .expected("буфер внутри потока растёт без reset()")
                .expectedGrowthPattern("linear")
                .expectedMemoryDomain("heap")
                .expectedDetection("G2: кандидат — byte[] внутреннего буфера")
                .retentionMechanism("ByteArrayOutputStream только дописывается")
                .classificationRationale("буфер потока растёт без reset()")
                .leakTypes("Stream Growth")
                .combination("single:ByteArrayOutputStreamGrowth")
                .param("chunkKiB", 32)
                .profile(GrowthProfile.constant())
                .load(60.0, 4.0)
                .seed(1309L)
                .mechanism(Leaks.ByteArrayOutputStreamGrowth::new)
                .build();
    }
}
