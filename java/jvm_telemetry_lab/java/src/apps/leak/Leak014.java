package apps.leak;

import lab.appkit.App;
import lab.appkit.AppDefinition;
import lab.appkit.GrowthProfile;
import lab.appkit.mech.Leaks;

/**
 * Unbounded Key Set: фильтр идемпотентности без политики вытеснения (LEAK_014)
 *
 * <p>Тип сценария: leak; класс: unbounded_growth.
 * Домен памяти: heap.
 * Механизм: множество ключей идемпотентности без лимита и TTL.</p>
 *
 * <p>Ожидаемое поведение: множество растёт неограниченно; это не утечка ссылки, а рост структуры</p>
 * <p>Ожидаемые телеметрические признаки: G1: рост; детектор должен отметить отсутствие вытеснения</p>
 *
 * <p>Авторская разметка сгенерирована tools/gen_apps.py; логика сценария задаётся исключительно составом механизмов и параметрами.</p>
 */
public final class Leak014 {
    public static void main(String[] args) {
        App.run(define());
    }

    public static AppDefinition define() {
        return AppDefinition.of("LEAK_014", "leak", "unbounded_growth")
                .description("Unbounded Key Set: фильтр идемпотентности без политики вытеснения")
                .expected("множество растёт неограниченно; это не утечка ссылки, а рост структуры")
                .expectedGrowthPattern("linear")
                .expectedMemoryDomain("heap")
                .expectedDetection("G1: рост; детектор должен отметить отсутствие вытеснения")
                .retentionMechanism("множество ключей идемпотентности без лимита и TTL")
                .classificationRationale("это не утечка ссылки, а неограниченный рост структуры")
                .leakTypes("Unbounded Key Set")
                .combination("single:UnboundedKeySet")
                .param("keysPerRequest", 20)
                .profile(GrowthProfile.constant())
                .load(80.0, 4.0)
                .seed(238L)
                .mechanism(Leaks.UnboundedKeySet::new)
                .build();
    }
}
