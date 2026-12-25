package apps.leak;

import lab.appkit.App;
import lab.appkit.AppDefinition;
import lab.appkit.GrowthProfile;
import lab.appkit.mech.Leaks;

/**
 * Direct ByteBuffer: прямой буфер удерживается ссылкой (LEAK_050)
 *
 * <p>Тип сценария: leak; класс: offheap_accumulation.
 * Домен памяти: offheap.
 * Механизм: прямой буфер удерживается ссылкой, Cleaner не срабатывает.</p>
 *
 * <p>Ожидаемое поведение: прямая память растёт, heap стабилен</p>
 * <p>Ожидаемые телеметрические признаки: H_native: residual growth при стабильном heap</p>
 *
 * <p>Авторская разметка сгенерирована tools/gen_apps.py; логика сценария задаётся исключительно составом механизмов и параметрами.</p>
 */
public final class Leak050 {
    public static void main(String[] args) {
        App.run(define());
    }

    public static AppDefinition define() {
        return AppDefinition.of("LEAK_050", "leak", "offheap_accumulation")
                .description("Direct ByteBuffer: прямой буфер удерживается ссылкой")
                .expected("прямая память растёт, heap стабилен")
                .expectedGrowthPattern("linear")
                .expectedMemoryDomain("offheap")
                .expectedDetection("H_native: residual growth при стабильном heap")
                .retentionMechanism("прямой буфер удерживается ссылкой, Cleaner не срабатывает")
                .classificationRationale("память вне кучи ограничена MaxDirectMemorySize и не видна GC")
                .leakTypes("Direct ByteBuffer")
                .combination("single:DirectByteBufferLeak")
                .param("bufferMiB", 4)
                .profile(GrowthProfile.constant())
                .load(40.0, 4.0)
                .seed(850L)
                .mechanism(Leaks.DirectByteBufferLeak::new)
                .build();
    }
}
