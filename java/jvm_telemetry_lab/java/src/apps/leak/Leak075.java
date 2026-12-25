package apps.leak;

import lab.appkit.App;
import lab.appkit.AppDefinition;
import lab.appkit.GrowthProfile;
import lab.appkit.mech.Leaks;

/**
 * WeakHashMap Misuse: ключи сильно удерживаются в другом списке (LEAK_075)
 *
 * <p>Тип сценария: leak; класс: unbounded_growth.
 * Домен памяти: heap.
 * Механизм: ключи WeakHashMap сильно удерживаются в другом месте.</p>
 *
 * <p>Ожидаемое поведение: записи никогда не вытесняются</p>
 * <p>Ожидаемые телеметрические признаки: G2: рост WeakHashMap-записей</p>
 *
 * <p>Авторская разметка сгенерирована tools/gen_apps.py; логика сценария задаётся исключительно составом механизмов и параметрами.</p>
 */
public final class Leak075 {
    public static void main(String[] args) {
        App.run(define());
    }

    public static AppDefinition define() {
        return AppDefinition.of("LEAK_075", "leak", "unbounded_growth")
                .description("WeakHashMap Misuse: ключи сильно удерживаются в другом списке")
                .expected("записи никогда не вытесняются")
                .expectedGrowthPattern("linear")
                .expectedMemoryDomain("heap")
                .expectedDetection("G2: рост WeakHashMap-записей")
                .retentionMechanism("ключи WeakHashMap сильно удерживаются в другом месте")
                .classificationRationale("записи никогда не вытесняются")
                .leakTypes("WeakHashMap Misuse")
                .combination("single:WeakHashMapMisuse")
                .param("valueKiB", 64)
                .profile(GrowthProfile.constant())
                .load(60.0, 4.0)
                .seed(1275L)
                .mechanism(Leaks.WeakHashMapMisuse::new)
                .build();
    }
}
