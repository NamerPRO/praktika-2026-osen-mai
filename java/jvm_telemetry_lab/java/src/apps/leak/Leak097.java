package apps.leak;

import lab.appkit.App;
import lab.appkit.AppDefinition;
import lab.appkit.GrowthProfile;
import lab.appkit.mech.Leaks;

/**
 * Комбинация: рост вне кучи + рост кучи (LEAK_097)
 *
 * <p>Тип сценария: leak; класс: offheap_accumulation.
 * Домен памяти: offheap, heap.
 * Механизм: прямой буфер удерживается ссылкой, Cleaner не срабатывает + статическая коллекция с постоянным ростом.</p>
 *
 * <p>Ожидаемое поведение: растут и heap, и off-heap</p>
 * <p>Ожидаемые телеметрические признаки: G1 + H_native: оба канала показывают рост</p>
 *
 * <p>Авторская разметка сгенерирована tools/gen_apps.py; логика сценария задаётся исключительно составом механизмов и параметрами.</p>
 */
public final class Leak097 {
    public static void main(String[] args) {
        App.run(define());
    }

    public static AppDefinition define() {
        return AppDefinition.of("LEAK_097", "leak", "offheap_accumulation")
                .description("Комбинация: рост вне кучи + рост кучи")
                .expected("растут и heap, и off-heap")
                .expectedGrowthPattern("linear")
                .expectedMemoryDomain("offheap,heap")
                .expectedDetection("G1 + H_native: оба канала показывают рост")
                .retentionMechanism("прямой буфер удерживается ссылкой, Cleaner не срабатывает + статическая коллекция с постоянным ростом")
                .classificationRationale("память вне кучи ограничена MaxDirectMemorySize и не видна GC | структура не имеет предела роста")
                .leakTypes("Direct ByteBuffer,Static Collection")
                .combination("DirectByteBufferLeak, StaticCollectionGrowth")
                .param("bufferMiB", 8)
                .param("bytes", 8192)
                .param("perRequest", 32)
                .profile(GrowthProfile.constant())
                .load(40.0, 4.0)
                .seed(1649L)
                .mechanism(Leaks.DirectByteBufferLeak::new)
                .mechanism(Leaks.StaticCollectionGrowth::new)
                .build();
    }
}
