package apps.leak;

import lab.appkit.App;
import lab.appkit.AppDefinition;
import lab.appkit.GrowthProfile;
import lab.appkit.mech.Leaks;

/**
 * DIY Cache с очень крупными значениями (LEAK_031)
 *
 * <p>Тип сценария: leak; класс: unbounded_growth.
 * Домен памяти: heap.
 * Механизм: HashMap-кэш без вытеснения и TTL.</p>
 *
 * <p>Ожидаемое поведение: очень быстрый рост, короткое время до OOM (в безопасном режиме)</p>
 * <p>Ожидаемые телеметрические признаки: G1: наклон высок; watchdog должен сработать</p>
 *
 * <p>Авторская разметка сгенерирована tools/gen_apps.py; логика сценария задаётся исключительно составом механизмов и параметрами.</p>
 */
public final class Leak031 {
    public static void main(String[] args) {
        App.run(define());
    }

    public static AppDefinition define() {
        return AppDefinition.of("LEAK_031", "leak", "unbounded_growth")
                .description("DIY Cache с очень крупными значениями")
                .expected("очень быстрый рост, короткое время до OOM (в безопасном режиме)")
                .expectedGrowthPattern("linear")
                .expectedMemoryDomain("heap")
                .expectedDetection("G1: наклон высок; watchdog должен сработать")
                .retentionMechanism("HashMap-кэш без вытеснения и TTL")
                .classificationRationale("карта растёт неограниченно и удерживает крупные значения")
                .leakTypes("DIY Cache")
                .combination("single:DiyCache")
                .param("keySpace", 500000)
                .param("valueKiB", 2048)
                .profile(GrowthProfile.constant())
                .load(20.0, 4.0)
                .seed(527L)
                .mechanism(Leaks.DiyCache::new)
                .build();
    }
}
