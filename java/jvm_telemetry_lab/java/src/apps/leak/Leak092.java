package apps.leak;

import lab.appkit.App;
import lab.appkit.AppDefinition;
import lab.appkit.GrowthProfile;
import lab.appkit.mech.Leaks;

/**
 * High-Cardinality Tags со ступенчатым ростом нагрузки (LEAK_092)
 *
 * <p>Тип сценария: leak; класс: unbounded_growth.
 * Домен памяти: heap.
 * Механизм: реестр метрик с уникальным значением тега на запрос.</p>
 *
 * <p>Ожидаемое поведение: ступенчатый рост числа метрических серий</p>
 * <p>Ожидаемые телеметрические признаки: G1: ступенчатый тренд; G2: рост реестра</p>
 *
 * <p>Авторская разметка сгенерирована tools/gen_apps.py; логика сценария задаётся исключительно составом механизмов и параметрами.</p>
 */
public final class Leak092 {
    public static void main(String[] args) {
        App.run(define());
    }

    public static AppDefinition define() {
        return AppDefinition.of("LEAK_092", "leak", "unbounded_growth")
                .description("High-Cardinality Tags со ступенчатым ростом нагрузки")
                .expected("ступенчатый рост числа метрических серий")
                .expectedGrowthPattern("step")
                .expectedMemoryDomain("heap")
                .expectedDetection("G1: ступенчатый тренд; G2: рост реестра")
                .retentionMechanism("реестр метрик с уникальным значением тега на запрос")
                .classificationRationale("число временных серий растёт неограниченно")
                .leakTypes("High-Cardinality Tags")
                .combination("single:HighCardinalityTags")
                .param("seriesPerRequest", 100)
                .profile(GrowthProfile.step(0.3, 45))
                .load(70.0, 4.0)
                .seed(1564L)
                .mechanism(Leaks.HighCardinalityTags::new)
                .build();
    }
}
