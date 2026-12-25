package apps.leak;

import lab.appkit.App;
import lab.appkit.AppDefinition;
import lab.appkit.GrowthProfile;
import lab.appkit.mech.Leaks;

/**
 * Direct ByteBuffer с крупными буферами (LEAK_051)
 *
 * <p>Тип сценария: leak; класс: offheap_accumulation.
 * Домен памяти: offheap.
 * Механизм: прямой буфер удерживается ссылкой, Cleaner не срабатывает.</p>
 *
 * <p>Ожидаемое поведение: быстрый рост off-heap</p>
 * <p>Ожидаемые телеметрические признаки: container: RSS растёт, heap стабилен</p>
 *
 * <p>Авторская разметка сгенерирована tools/gen_apps.py; логика сценария задаётся исключительно составом механизмов и параметрами.</p>
 */
public final class Leak051 {
    public static void main(String[] args) {
        App.run(define());
    }

    public static AppDefinition define() {
        return AppDefinition.of("LEAK_051", "leak", "offheap_accumulation")
                .description("Direct ByteBuffer с крупными буферами")
                .expected("быстрый рост off-heap")
                .expectedGrowthPattern("linear")
                .expectedMemoryDomain("offheap")
                .expectedDetection("container: RSS растёт, heap стабилен")
                .retentionMechanism("прямой буфер удерживается ссылкой, Cleaner не срабатывает")
                .classificationRationale("память вне кучи ограничена MaxDirectMemorySize и не видна GC")
                .leakTypes("Direct ByteBuffer")
                .combination("single:DirectByteBufferLeak")
                .param("bufferMiB", 16)
                .profile(GrowthProfile.constant())
                .load(30.0, 4.0)
                .seed(867L)
                .mechanism(Leaks.DirectByteBufferLeak::new)
                .build();
    }
}
