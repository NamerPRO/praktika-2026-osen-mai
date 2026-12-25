package apps.leak;

import lab.appkit.App;
import lab.appkit.AppDefinition;
import lab.appkit.GrowthProfile;
import lab.appkit.mech.Leaks;

/**
 * Static Collection Growth: статический список с постоянным ростом (LEAK_073)
 *
 * <p>Тип сценария: leak; класс: unbounded_growth.
 * Домен памяти: heap.
 * Механизм: статическая коллекция с постоянным ростом.</p>
 *
 * <p>Ожидаемое поведение: простой устойчивый рост структуры</p>
 * <p>Ожидаемые телеметрические признаки: G1: рост; G2: кандидат — Object[] массива списка</p>
 *
 * <p>Авторская разметка сгенерирована tools/gen_apps.py; логика сценария задаётся исключительно составом механизмов и параметрами.</p>
 */
public final class Leak073 {
    public static void main(String[] args) {
        App.run(define());
    }

    public static AppDefinition define() {
        return AppDefinition.of("LEAK_073", "leak", "unbounded_growth")
                .description("Static Collection Growth: статический список с постоянным ростом")
                .expected("простой устойчивый рост структуры")
                .expectedGrowthPattern("linear")
                .expectedMemoryDomain("heap")
                .expectedDetection("G1: рост; G2: кандидат — Object[] массива списка")
                .retentionMechanism("статическая коллекция с постоянным ростом")
                .classificationRationale("структура не имеет предела роста")
                .leakTypes("Static Collection")
                .combination("single:StaticCollectionGrowth")
                .param("bytes", 4096)
                .param("perRequest", 64)
                .profile(GrowthProfile.constant())
                .load(60.0, 4.0)
                .seed(1241L)
                .mechanism(Leaks.StaticCollectionGrowth::new)
                .build();
    }
}
