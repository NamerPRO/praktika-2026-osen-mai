package apps.leak;

import lab.appkit.App;
import lab.appkit.AppDefinition;
import lab.appkit.GrowthProfile;
import lab.appkit.mech.Leaks;

/**
 * Unbounded Key Set: много ключей на запрос (LEAK_015)
 *
 * <p>Тип сценария: leak; класс: unbounded_growth.
 * Домен памяти: heap.
 * Механизм: множество ключей идемпотентности без лимита и TTL.</p>
 *
 * <p>Ожидаемое поведение: ускоренный рост множества</p>
 * <p>Ожидаемые телеметрические признаки: G1: крутой наклон; риск OOM</p>
 *
 * <p>Авторская разметка сгенерирована tools/gen_apps.py; логика сценария задаётся исключительно составом механизмов и параметрами.</p>
 */
public final class Leak015 {
    public static void main(String[] args) {
        App.run(define());
    }

    public static AppDefinition define() {
        return AppDefinition.of("LEAK_015", "leak", "unbounded_growth")
                .description("Unbounded Key Set: много ключей на запрос")
                .expected("ускоренный рост множества")
                .expectedGrowthPattern("linear")
                .expectedMemoryDomain("heap")
                .expectedDetection("G1: крутой наклон; риск OOM")
                .retentionMechanism("множество ключей идемпотентности без лимита и TTL")
                .classificationRationale("это не утечка ссылки, а неограниченный рост структуры")
                .leakTypes("Unbounded Key Set")
                .combination("single:UnboundedKeySet")
                .param("keysPerRequest", 200)
                .profile(GrowthProfile.constant())
                .load(50.0, 8.0)
                .seed(255L)
                .mechanism(Leaks.UnboundedKeySet::new)
                .build();
    }
}
