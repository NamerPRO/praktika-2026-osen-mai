package apps.leak;

import lab.appkit.App;
import lab.appkit.AppDefinition;
import lab.appkit.GrowthProfile;
import lab.appkit.mech.Leaks;

/**
 * DIY Cache: HashMap-кэш без вытеснения, мелкие значения (LEAK_029)
 *
 * <p>Тип сценария: leak; класс: unbounded_growth.
 * Домен памяти: heap.
 * Механизм: HashMap-кэш без вытеснения и TTL.</p>
 *
 * <p>Ожидаемое поведение: медленный рост при высоком RPS</p>
 * <p>Ожидаемые телеметрические признаки: G1: устойчивый рост; G2: кандидат — byte[] значения</p>
 *
 * <p>Авторская разметка сгенерирована tools/gen_apps.py; логика сценария задаётся исключительно составом механизмов и параметрами.</p>
 */
public final class Leak029 {
    public static void main(String[] args) {
        App.run(define());
    }

    public static AppDefinition define() {
        return AppDefinition.of("LEAK_029", "leak", "unbounded_growth")
                .description("DIY Cache: HashMap-кэш без вытеснения, мелкие значения")
                .expected("медленный рост при высоком RPS")
                .expectedGrowthPattern("linear")
                .expectedMemoryDomain("heap")
                .expectedDetection("G1: устойчивый рост; G2: кандидат — byte[] значения")
                .retentionMechanism("HashMap-кэш без вытеснения и TTL")
                .classificationRationale("карта растёт неограниченно и удерживает крупные значения")
                .leakTypes("DIY Cache")
                .combination("single:DiyCache")
                .param("keySpace", 2000000)
                .param("valueKiB", 64)
                .profile(GrowthProfile.constant())
                .load(80.0, 6.0)
                .seed(493L)
                .mechanism(Leaks.DiyCache::new)
                .build();
    }
}
