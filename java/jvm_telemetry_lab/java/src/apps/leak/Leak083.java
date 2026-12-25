package apps.leak;

import lab.appkit.App;
import lab.appkit.AppDefinition;
import lab.appkit.GrowthProfile;
import lab.appkit.mech.Leaks;

/**
 * Stream Leak: незакрытые потоки удерживают буферы (LEAK_083)
 *
 * <p>Тип сценария: leak; класс: resource_leak.
 * Домен памяти: heap.
 * Механизм: потоки не закрываются и удерживают буферы.</p>
 *
 * <p>Ожидаемое поведение: незакрытые ресурсы остаются достижимыми</p>
 * <p>Ожидаемые телеметрические признаки: G2: кандидат — FakeInputStream</p>
 *
 * <p>Авторская разметка сгенерирована tools/gen_apps.py; логика сценария задаётся исключительно составом механизмов и параметрами.</p>
 */
public final class Leak083 {
    public static void main(String[] args) {
        App.run(define());
    }

    public static AppDefinition define() {
        return AppDefinition.of("LEAK_083", "leak", "resource_leak")
                .description("Stream Leak: незакрытые потоки удерживают буферы")
                .expected("незакрытые ресурсы остаются достижимыми")
                .expectedGrowthPattern("linear")
                .expectedMemoryDomain("heap")
                .expectedDetection("G2: кандидат — FakeInputStream")
                .retentionMechanism("потоки не закрываются и удерживают буферы")
                .classificationRationale("незакрытые ресурсы остаются достижимыми")
                .leakTypes("Stream Leak")
                .combination("single:StreamLeak")
                .param("bufferKiB", 256)
                .profile(GrowthProfile.constant())
                .load(50.0, 4.0)
                .seed(1411L)
                .mechanism(Leaks.StreamLeak::new)
                .build();
    }
}
