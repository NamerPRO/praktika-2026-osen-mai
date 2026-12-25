package apps.leak;

import lab.appkit.App;
import lab.appkit.AppDefinition;
import lab.appkit.GrowthProfile;
import lab.appkit.mech.Leaks;

/**
 * Long Stack Frame: увеличенный DTO 16 МиБ и длительная задержка увеличивают объём удержания (LEAK_002)
 *
 * <p>Тип сценария: non_leak_transient; класс: transient_retention.
 * Домен памяти: heap.
 * Механизм: локальная переменная метода удерживает крупный DTO до выхода из метода.</p>
 *
 * <p>Ожидаемое поведение: временное удержание DTO на время запроса; после выхода объект недостижим — базовый уровень heap не растёт</p>
 * <p>Ожидаемые телеметрические признаки: G1: базовая линия плоская; возможны кратковременные пики</p>
 *
 * <p>Авторская разметка сгенерирована tools/gen_apps.py; логика сценария задаётся исключительно составом механизмов и параметрами.</p>
 */
public final class Leak002 {
    public static void main(String[] args) {
        App.run(define());
    }

    public static AppDefinition define() {
        return AppDefinition.of("LEAK_002", "non_leak_transient", "transient_retention")
                .description("Long Stack Frame: увеличенный DTO 16 МиБ и длительная задержка увеличивают объём удержания")
                .expected("временное удержание DTO на время запроса; после выхода объект недостижим — базовый уровень heap не растёт")
                .expectedGrowthPattern("linear")
                .expectedMemoryDomain("heap")
                .expectedDetection("G1: базовая линия плоская; возможны кратковременные пики")
                .retentionMechanism("локальная переменная метода удерживает крупный DTO до выхода из метода")
                .classificationRationale("объект, ненужный после извлечения полей, остаётся достижимым из GC root-стека")
                .leakTypes("Long Stack Frame")
                .combination("single:LongStackFrame")
                .param("dtoMiB", 16)
                .param("slowMs", 1000)
                .profile(GrowthProfile.constant())
                .load(60.0, 16.0)
                .seed(34L)
                .mechanism(Leaks.LongStackFrame::new)
                .build();
    }
}
