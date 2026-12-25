package apps.leak;

import lab.appkit.App;
import lab.appkit.AppDefinition;
import lab.appkit.GrowthProfile;
import lab.appkit.mech.Leaks;

/**
 * Mapped Byte Buffer: отображаемый регион удерживается ссылкой (LEAK_055)
 *
 * <p>Тип сценария: leak; класс: offheap_accumulation.
 * Домен памяти: offheap, native.
 * Механизм: MappedByteBuffer удерживается ссылкой.</p>
 *
 * <p>Ожидаемое поведение: mapped memory растёт, heap стабилен</p>
 * <p>Ожидаемые телеметрические признаки: container + BufferPool mapped: рост вне кучи</p>
 *
 * <p>Авторская разметка сгенерирована tools/gen_apps.py; логика сценария задаётся исключительно составом механизмов и параметрами.</p>
 */
public final class Leak055 {
    public static void main(String[] args) {
        App.run(define());
    }

    public static AppDefinition define() {
        return AppDefinition.of("LEAK_055", "leak", "offheap_accumulation")
                .description("Mapped Byte Buffer: отображаемый регион удерживается ссылкой")
                .expected("mapped memory растёт, heap стабилен")
                .expectedGrowthPattern("linear")
                .expectedMemoryDomain("offheap,native")
                .expectedDetection("container + BufferPool mapped: рост вне кучи")
                .retentionMechanism("MappedByteBuffer удерживается ссылкой")
                .classificationRationale("отображаемая память остаётся занятой")
                .leakTypes("Mapped ByteBuffer")
                .combination("single:MappedBufferLeak")
                .param("mapMiB", 8)
                .profile(GrowthProfile.constant())
                .load(30.0, 4.0)
                .seed(935L)
                .mechanism(Leaks.MappedBufferLeak::new)
                .build();
    }
}
