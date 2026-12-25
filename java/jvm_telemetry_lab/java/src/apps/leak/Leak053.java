package apps.leak;

import lab.appkit.App;
import lab.appkit.AppDefinition;
import lab.appkit.GrowthProfile;
import lab.appkit.mech.Leaks;

/**
 * Native Fragmentation: чередующиеся выделения/освобождения разных размеров (LEAK_053)
 *
 * <p>Тип сценария: leak; класс: native_fragmentation.
 * Домен памяти: native.
 * Механизм: чередующиеся выделения/освобождения буферов разных размеров.</p>
 *
 * <p>Ожидаемое поведение: живые данные ~50% RSS, остальное — дырки; heap стабилен</p>
 * <p>Ожидаемые телеметрические признаки: container: RSS выше ожидаемого при стабильном heap</p>
 *
 * <p>Авторская разметка сгенерирована tools/gen_apps.py; логика сценария задаётся исключительно составом механизмов и параметрами.</p>
 */
public final class Leak053 {
    public static void main(String[] args) {
        App.run(define());
    }

    public static AppDefinition define() {
        return AppDefinition.of("LEAK_053", "leak", "native_fragmentation")
                .description("Native Fragmentation: чередующиеся выделения/освобождения разных размеров")
                .expected("живые данные ~50% RSS, остальное — дырки; heap стабилен")
                .expectedGrowthPattern("constant")
                .expectedMemoryDomain("native")
                .expectedDetection("container: RSS выше ожидаемого при стабильном heap")
                .retentionMechanism("чередующиеся выделения/освобождения буферов разных размеров")
                .classificationRationale("освобождённые блоки дробят память на дырки; RSS не падает")
                .leakTypes("Native Fragmentation")
                .combination("single:NativeFragmentation")
                .param("liveLimit", 2000)
                .param("maxKiB", 4096)
                .param("minKiB", 16)
                .param("opsPerStep", 40)
                .profile(GrowthProfile.constant())
                .load(60.0, 4.0)
                .seed(901L)
                .mechanism(Leaks.NativeFragmentation::new)
                .build();
    }
}
