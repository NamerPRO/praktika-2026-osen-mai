package apps.leak;

import lab.appkit.App;
import lab.appkit.AppDefinition;
import lab.appkit.GrowthProfile;
import lab.appkit.mech.Leaks;

/**
 * High-Cardinality Tags с высокой кардинальностью (LEAK_035)
 *
 * <p>Тип сценария: leak; класс: unbounded_growth.
 * Домен памяти: heap.
 * Механизм: реестр метрик с уникальным значением тега на запрос.</p>
 *
 * <p>Ожидаемое поведение: очень быстрое число временных серий</p>
 * <p>Ожидаемые телеметрические признаки: G1: рост; G2: концентрация на классах реестра</p>
 *
 * <p>Авторская разметка сгенерирована tools/gen_apps.py; логика сценария задаётся исключительно составом механизмов и параметрами.</p>
 */
public final class Leak035 {
    public static void main(String[] args) {
        App.run(define());
    }

    public static AppDefinition define() {
        return AppDefinition.of("LEAK_035", "leak", "unbounded_growth")
                .description("High-Cardinality Tags с высокой кардинальностью")
                .expected("очень быстрое число временных серий")
                .expectedGrowthPattern("linear")
                .expectedMemoryDomain("heap")
                .expectedDetection("G1: рост; G2: концентрация на классах реестра")
                .retentionMechanism("реестр метрик с уникальным значением тега на запрос")
                .classificationRationale("число временных серий растёт неограниченно")
                .leakTypes("High-Cardinality Tags")
                .combination("single:HighCardinalityTags")
                .param("seriesPerRequest", 200)
                .profile(GrowthProfile.constant())
                .load(40.0, 4.0)
                .seed(595L)
                .mechanism(Leaks.HighCardinalityTags::new)
                .build();
    }
}
