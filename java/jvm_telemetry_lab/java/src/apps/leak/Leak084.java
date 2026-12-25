package apps.leak;

import lab.appkit.App;
import lab.appkit.AppDefinition;
import lab.appkit.GrowthProfile;
import lab.appkit.mech.Leaks;

/**
 * Stream Leak с крупными буферами (LEAK_084)
 *
 * <p>Тип сценария: leak; класс: resource_leak.
 * Домен памяти: heap.
 * Механизм: потоки не закрываются и удерживают буферы.</p>
 *
 * <p>Ожидаемое поведение: быстрый рост</p>
 * <p>Ожидаемые телеметрические признаки: G1: крутой рост</p>
 *
 * <p>Авторская разметка сгенерирована tools/gen_apps.py; логика сценария задаётся исключительно составом механизмов и параметрами.</p>
 */
public final class Leak084 {
    public static void main(String[] args) {
        App.run(define());
    }

    public static AppDefinition define() {
        return AppDefinition.of("LEAK_084", "leak", "resource_leak")
                .description("Stream Leak с крупными буферами")
                .expected("быстрый рост")
                .expectedGrowthPattern("linear")
                .expectedMemoryDomain("heap")
                .expectedDetection("G1: крутой рост")
                .retentionMechanism("потоки не закрываются и удерживают буферы")
                .classificationRationale("незакрытые ресурсы остаются достижимыми")
                .leakTypes("Stream Leak")
                .combination("single:StreamLeak")
                .param("bufferKiB", 1024)
                .profile(GrowthProfile.constant())
                .load(30.0, 4.0)
                .seed(1428L)
                .mechanism(Leaks.StreamLeak::new)
                .build();
    }
}
