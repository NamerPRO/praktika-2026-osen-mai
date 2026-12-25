package apps.leak;

import lab.appkit.App;
import lab.appkit.AppDefinition;
import lab.appkit.GrowthProfile;
import lab.appkit.mech.Leaks;

/**
 * Комбинация: удержание прямых буферов + фрагментация нативной памяти (LEAK_100)
 *
 * <p>Тип сценария: leak; класс: offheap_accumulation.
 * Домен памяти: offheap, native.
 * Механизм: прямой буфер удерживается ссылкой, Cleaner не срабатывает + чередующиеся выделения/освобождения буферов разных размеров.</p>
 *
 * <p>Ожидаемое поведение: off-heap растёт и фрагментируется, heap стабилен</p>
 * <p>Ожидаемые телеметрические признаки: H_native: residual growth + фрагментация</p>
 *
 * <p>Авторская разметка сгенерирована tools/gen_apps.py; логика сценария задаётся исключительно составом механизмов и параметрами.</p>
 */
public final class Leak100 {
    public static void main(String[] args) {
        App.run(define());
    }

    public static AppDefinition define() {
        return AppDefinition.of("LEAK_100", "leak", "offheap_accumulation")
                .description("Комбинация: удержание прямых буферов + фрагментация нативной памяти")
                .expected("off-heap растёт и фрагментируется, heap стабилен")
                .expectedGrowthPattern("linear")
                .expectedMemoryDomain("offheap,native")
                .expectedDetection("H_native: residual growth + фрагментация")
                .retentionMechanism("прямой буфер удерживается ссылкой, Cleaner не срабатывает + чередующиеся выделения/освобождения буферов разных размеров")
                .classificationRationale("память вне кучи ограничена MaxDirectMemorySize и не видна GC | освобождённые блоки дробят память на дырки; RSS не падает")
                .leakTypes("Direct ByteBuffer,Native Fragmentation")
                .combination("DirectByteBufferLeak, NativeFragmentation")
                .param("bufferMiB", 4)
                .param("maxKiB", 4096)
                .param("minKiB", 16)
                .param("opsPerStep", 40)
                .profile(GrowthProfile.constant())
                .load(50.0, 4.0)
                .seed(1700L)
                .mechanism(Leaks.DirectByteBufferLeak::new)
                .mechanism(Leaks.NativeFragmentation::new)
                .build();
    }
}
