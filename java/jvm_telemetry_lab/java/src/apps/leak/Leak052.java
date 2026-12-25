package apps.leak;

import lab.appkit.App;
import lab.appkit.AppDefinition;
import lab.appkit.GrowthProfile;
import lab.appkit.mech.Leaks;

/**
 * Direct ByteBuffer с мелкими буферами и высоким RPS (LEAK_052)
 *
 * <p>Тип сценария: leak; класс: offheap_accumulation.
 * Домен памяти: offheap.
 * Механизм: прямой буфер удерживается ссылкой, Cleaner не срабатывает.</p>
 *
 * <p>Ожидаемое поведение: медленный, но устойчивый рост off-heap</p>
 * <p>Ожидаемые телеметрические признаки: container: медленный residual growth</p>
 *
 * <p>Авторская разметка сгенерирована tools/gen_apps.py; логика сценария задаётся исключительно составом механизмов и параметрами.</p>
 */
public final class Leak052 {
    public static void main(String[] args) {
        App.run(define());
    }

    public static AppDefinition define() {
        return AppDefinition.of("LEAK_052", "leak", "offheap_accumulation")
                .description("Direct ByteBuffer с мелкими буферами и высоким RPS")
                .expected("медленный, но устойчивый рост off-heap")
                .expectedGrowthPattern("linear")
                .expectedMemoryDomain("offheap")
                .expectedDetection("container: медленный residual growth")
                .retentionMechanism("прямой буфер удерживается ссылкой, Cleaner не срабатывает")
                .classificationRationale("память вне кучи ограничена MaxDirectMemorySize и не видна GC")
                .leakTypes("Direct ByteBuffer")
                .combination("single:DirectByteBufferLeak")
                .param("bufferMiB", 1)
                .profile(GrowthProfile.constant())
                .load(100.0, 6.0)
                .seed(884L)
                .mechanism(Leaks.DirectByteBufferLeak::new)
                .build();
    }
}
