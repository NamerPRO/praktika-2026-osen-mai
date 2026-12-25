package apps.leak;

import lab.appkit.App;
import lab.appkit.AppDefinition;
import lab.appkit.GrowthProfile;
import lab.appkit.mech.Leaks;

/**
 * DIY Cache с крупными значениями 512 КиБ (LEAK_030)
 *
 * <p>Тип сценария: leak; класс: unbounded_growth.
 * Домен памяти: heap.
 * Механизм: HashMap-кэш без вытеснения и TTL.</p>
 *
 * <p>Ожидаемое поведение: быстрый рост объёма кэша</p>
 * <p>Ожидаемые телеметрические признаки: G1: крутой наклон; риск OOM конечен</p>
 *
 * <p>Авторская разметка сгенерирована tools/gen_apps.py; логика сценария задаётся исключительно составом механизмов и параметрами.</p>
 */
public final class Leak030 {
    public static void main(String[] args) {
        App.run(define());
    }

    public static AppDefinition define() {
        return AppDefinition.of("LEAK_030", "leak", "unbounded_growth")
                .description("DIY Cache с крупными значениями 512 КиБ")
                .expected("быстрый рост объёма кэша")
                .expectedGrowthPattern("linear")
                .expectedMemoryDomain("heap")
                .expectedDetection("G1: крутой наклон; риск OOM конечен")
                .retentionMechanism("HashMap-кэш без вытеснения и TTL")
                .classificationRationale("карта растёт неограниченно и удерживает крупные значения")
                .leakTypes("DIY Cache")
                .combination("single:DiyCache")
                .param("keySpace", 1000000)
                .param("valueKiB", 512)
                .profile(GrowthProfile.constant())
                .load(40.0, 6.0)
                .seed(510L)
                .mechanism(Leaks.DiyCache::new)
                .build();
    }
}
