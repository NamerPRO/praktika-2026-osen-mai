package apps.leak;

import lab.appkit.App;
import lab.appkit.AppDefinition;
import lab.appkit.GrowthProfile;
import lab.appkit.mech.Leaks;

/**
 * Mapped Byte Buffer с крупными регионами (LEAK_056)
 *
 * <p>Тип сценария: leak; класс: offheap_accumulation.
 * Домен памяти: offheap, native.
 * Механизм: MappedByteBuffer удерживается ссылкой.</p>
 *
 * <p>Ожидаемое поведение: быстрый рост mapped-памяти</p>
 * <p>Ожидаемые телеметрические признаки: H_native: residual growth</p>
 *
 * <p>Авторская разметка сгенерирована tools/gen_apps.py; логика сценария задаётся исключительно составом механизмов и параметрами.</p>
 */
public final class Leak056 {
    public static void main(String[] args) {
        App.run(define());
    }

    public static AppDefinition define() {
        return AppDefinition.of("LEAK_056", "leak", "offheap_accumulation")
                .description("Mapped Byte Buffer с крупными регионами")
                .expected("быстрый рост mapped-памяти")
                .expectedGrowthPattern("linear")
                .expectedMemoryDomain("offheap,native")
                .expectedDetection("H_native: residual growth")
                .retentionMechanism("MappedByteBuffer удерживается ссылкой")
                .classificationRationale("отображаемая память остаётся занятой")
                .leakTypes("Mapped ByteBuffer")
                .combination("single:MappedBufferLeak")
                .param("mapMiB", 32)
                .profile(GrowthProfile.constant())
                .load(20.0, 4.0)
                .seed(952L)
                .mechanism(Leaks.MappedBufferLeak::new)
                .build();
    }
}
