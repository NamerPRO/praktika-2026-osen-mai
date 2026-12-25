package apps.leak;

import lab.appkit.App;
import lab.appkit.AppDefinition;
import lab.appkit.GrowthProfile;
import lab.appkit.mech.Leaks;

/**
 * Native Fragmentation с интенсивным чередованием (LEAK_054)
 *
 * <p>Тип сценария: leak; класс: native_fragmentation.
 * Домен памяти: native.
 * Механизм: чередующиеся выделения/освобождения буферов разных размеров.</p>
 *
 * <p>Ожидаемое поведение: высокая фрагментация, RSS растёт без роста heap</p>
 * <p>Ожидаемые телеметрические признаки: container: residual growth, G1 нейтрален</p>
 *
 * <p>Авторская разметка сгенерирована tools/gen_apps.py; логика сценария задаётся исключительно составом механизмов и параметрами.</p>
 */
public final class Leak054 {
    public static void main(String[] args) {
        App.run(define());
    }

    public static AppDefinition define() {
        return AppDefinition.of("LEAK_054", "leak", "native_fragmentation")
                .description("Native Fragmentation с интенсивным чередованием")
                .expected("высокая фрагментация, RSS растёт без роста heap")
                .expectedGrowthPattern("constant")
                .expectedMemoryDomain("native")
                .expectedDetection("container: residual growth, G1 нейтрален")
                .retentionMechanism("чередующиеся выделения/освобождения буферов разных размеров")
                .classificationRationale("освобождённые блоки дробят память на дырки; RSS не падает")
                .leakTypes("Native Fragmentation")
                .combination("single:NativeFragmentation")
                .param("liveLimit", 4000)
                .param("maxKiB", 8192)
                .param("minKiB", 8)
                .param("opsPerStep", 200)
                .profile(GrowthProfile.constant())
                .load(80.0, 4.0)
                .seed(918L)
                .mechanism(Leaks.NativeFragmentation::new)
                .build();
    }
}
