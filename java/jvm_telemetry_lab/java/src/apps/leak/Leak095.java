package apps.leak;

import lab.appkit.App;
import lab.appkit.AppDefinition;
import lab.appkit.GrowthProfile;
import lab.appkit.mech.Leaks;

/**
 * Комбинация: высококардинальные метки + рост кэша (LEAK_095)
 *
 * <p>Тип сценария: leak; класс: unbounded_growth.
 * Домен памяти: heap.
 * Механизм: реестр метрик с уникальным значением тега на запрос + HashMap-кэш без вытеснения и TTL.</p>
 *
 * <p>Ожидаемое поведение: растут реестр метрик и кэш</p>
 * <p>Ожидаемые телеметрические признаки: G2: два кандидата роста</p>
 *
 * <p>Авторская разметка сгенерирована tools/gen_apps.py; логика сценария задаётся исключительно составом механизмов и параметрами.</p>
 */
public final class Leak095 {
    public static void main(String[] args) {
        App.run(define());
    }

    public static AppDefinition define() {
        return AppDefinition.of("LEAK_095", "leak", "unbounded_growth")
                .description("Комбинация: высококардинальные метки + рост кэша")
                .expected("растут реестр метрик и кэш")
                .expectedGrowthPattern("linear")
                .expectedMemoryDomain("heap")
                .expectedDetection("G2: два кандидата роста")
                .retentionMechanism("реестр метрик с уникальным значением тега на запрос + HashMap-кэш без вытеснения и TTL")
                .classificationRationale("число временных серий растёт неограниченно | карта растёт неограниченно и удерживает крупные значения")
                .leakTypes("High-Cardinality Tags,DIY Cache")
                .combination("HighCardinalityTags, DiyCache")
                .param("seriesPerRequest", 20)
                .param("keySpace", 800000)
                .param("valueKiB", 128)
                .profile(GrowthProfile.constant())
                .load(60.0, 4.0)
                .seed(1615L)
                .mechanism(Leaks.HighCardinalityTags::new)
                .mechanism(Leaks.DiyCache::new)
                .build();
    }
}
