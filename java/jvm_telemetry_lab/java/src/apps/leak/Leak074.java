package apps.leak;

import lab.appkit.App;
import lab.appkit.AppDefinition;
import lab.appkit.GrowthProfile;
import lab.appkit.mech.Leaks;

/**
 * Static Collection Growth с крупными элементами (LEAK_074)
 *
 * <p>Тип сценария: leak; класс: unbounded_growth.
 * Домен памяти: heap.
 * Механизм: статическая коллекция с постоянным ростом.</p>
 *
 * <p>Ожидаемое поведение: быстрый рост при малом числе объектов</p>
 * <p>Ожидаемые телеметрические признаки: G2: кандидат — byte[]</p>
 *
 * <p>Авторская разметка сгенерирована tools/gen_apps.py; логика сценария задаётся исключительно составом механизмов и параметрами.</p>
 */
public final class Leak074 {
    public static void main(String[] args) {
        App.run(define());
    }

    public static AppDefinition define() {
        return AppDefinition.of("LEAK_074", "leak", "unbounded_growth")
                .description("Static Collection Growth с крупными элементами")
                .expected("быстрый рост при малом числе объектов")
                .expectedGrowthPattern("linear")
                .expectedMemoryDomain("heap")
                .expectedDetection("G2: кандидат — byte[]")
                .retentionMechanism("статическая коллекция с постоянным ростом")
                .classificationRationale("структура не имеет предела роста")
                .leakTypes("Static Collection")
                .combination("single:StaticCollectionGrowth")
                .param("bytes", 32768)
                .param("perRequest", 16)
                .profile(GrowthProfile.constant())
                .load(40.0, 4.0)
                .seed(1258L)
                .mechanism(Leaks.StaticCollectionGrowth::new)
                .build();
    }
}
