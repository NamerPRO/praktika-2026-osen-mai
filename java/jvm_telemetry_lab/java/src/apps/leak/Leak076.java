package apps.leak;

import lab.appkit.App;
import lab.appkit.AppDefinition;
import lab.appkit.GrowthProfile;
import lab.appkit.mech.Leaks;

/**
 * WeakHashMap Misuse с крупными значениями (LEAK_076)
 *
 * <p>Тип сценария: leak; класс: unbounded_growth.
 * Домен памяти: heap.
 * Механизм: ключи WeakHashMap сильно удерживаются в другом месте.</p>
 *
 * <p>Ожидаемое поведение: быстрый рост</p>
 * <p>Ожидаемые телеметрические признаки: G1: крутой рост</p>
 *
 * <p>Авторская разметка сгенерирована tools/gen_apps.py; логика сценария задаётся исключительно составом механизмов и параметрами.</p>
 */
public final class Leak076 {
    public static void main(String[] args) {
        App.run(define());
    }

    public static AppDefinition define() {
        return AppDefinition.of("LEAK_076", "leak", "unbounded_growth")
                .description("WeakHashMap Misuse с крупными значениями")
                .expected("быстрый рост")
                .expectedGrowthPattern("linear")
                .expectedMemoryDomain("heap")
                .expectedDetection("G1: крутой рост")
                .retentionMechanism("ключи WeakHashMap сильно удерживаются в другом месте")
                .classificationRationale("записи никогда не вытесняются")
                .leakTypes("WeakHashMap Misuse")
                .combination("single:WeakHashMapMisuse")
                .param("valueKiB", 256)
                .profile(GrowthProfile.constant())
                .load(40.0, 4.0)
                .seed(1292L)
                .mechanism(Leaks.WeakHashMapMisuse::new)
                .build();
    }
}
