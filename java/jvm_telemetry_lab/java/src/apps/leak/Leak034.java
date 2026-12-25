package apps.leak;

import lab.appkit.App;
import lab.appkit.AppDefinition;
import lab.appkit.GrowthProfile;
import lab.appkit.mech.Leaks;

/**
 * High-Cardinality Tags: UUID в значении тега метрики (LEAK_034)
 *
 * <p>Тип сценария: leak; класс: unbounded_growth.
 * Домен памяти: heap.
 * Механизм: реестр метрик с уникальным значением тега на запрос.</p>
 *
 * <p>Ожидаемое поведение: реестр метрик растёт неограниченно</p>
 * <p>Ожидаемые телеметрические признаки: G2: кандидат — Map$Node / double[] серий</p>
 *
 * <p>Авторская разметка сгенерирована tools/gen_apps.py; логика сценария задаётся исключительно составом механизмов и параметрами.</p>
 */
public final class Leak034 {
    public static void main(String[] args) {
        App.run(define());
    }

    public static AppDefinition define() {
        return AppDefinition.of("LEAK_034", "leak", "unbounded_growth")
                .description("High-Cardinality Tags: UUID в значении тега метрики")
                .expected("реестр метрик растёт неограниченно")
                .expectedGrowthPattern("linear")
                .expectedMemoryDomain("heap")
                .expectedDetection("G2: кандидат — Map$Node / double[] серий")
                .retentionMechanism("реестр метрик с уникальным значением тега на запрос")
                .classificationRationale("число временных серий растёт неограниченно")
                .leakTypes("High-Cardinality Tags")
                .combination("single:HighCardinalityTags")
                .param("seriesPerRequest", 50)
                .profile(GrowthProfile.constant())
                .load(60.0, 4.0)
                .seed(578L)
                .mechanism(Leaks.HighCardinalityTags::new)
                .build();
    }
}
