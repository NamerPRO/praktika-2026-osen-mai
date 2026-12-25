package apps.leak;

import lab.appkit.App;
import lab.appkit.AppDefinition;
import lab.appkit.GrowthProfile;
import lab.appkit.mech.Leaks;

/**
 * Утечка с отложенным проявлением: кэш начинает расти после периода прогрева (LEAK_091)
 *
 * <p>Тип сценария: leak; класс: unbounded_growth.
 * Домен памяти: heap.
 * Механизм: HashMap-кэш без вытеснения и TTL.</p>
 *
 * <p>Ожидаемое поведение: первые ~120 с медленный рост, затем устойчивая линейная утечка</p>
 * <p>Ожидаемые телеметрические признаки: проверка взаимодействия прогрев/G1: тренд должен проявиться после Tw</p>
 *
 * <p>Авторская разметка сгенерирована tools/gen_apps.py; логика сценария задаётся исключительно составом механизмов и параметрами.</p>
 */
public final class Leak091 {
    public static void main(String[] args) {
        App.run(define());
    }

    public static AppDefinition define() {
        return AppDefinition.of("LEAK_091", "leak", "unbounded_growth")
                .description("Утечка с отложенным проявлением: кэш начинает расти после периода прогрева")
                .expected("первые ~120 с медленный рост, затем устойчивая линейная утечка")
                .expectedGrowthPattern("delayed_linear")
                .expectedMemoryDomain("heap")
                .expectedDetection("проверка взаимодействия прогрев/G1: тренд должен проявиться после Tw")
                .retentionMechanism("HashMap-кэш без вытеснения и TTL")
                .classificationRationale("карта растёт неограниченно и удерживает крупные значения")
                .leakTypes("DIY Cache")
                .combination("single:DiyCache")
                .param("keySpace", 800000)
                .param("valueKiB", 256)
                .profile(GrowthProfile.delayed(120, 1.0))
                .load(60.0, 4.0)
                .seed(1547L)
                .mechanism(Leaks.DiyCache::new)
                .build();
    }
}
