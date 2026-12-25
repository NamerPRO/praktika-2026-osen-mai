package apps.leak;

import lab.appkit.App;
import lab.appkit.AppDefinition;
import lab.appkit.GrowthProfile;
import lab.appkit.mech.Leaks;

/**
 * Inner Class Reference: крупный внешний объект 64 МиБ удерживается через this$0 (LEAK_005)
 *
 * <p>Тип сценария: leak; класс: heap_retention.
 * Домен памяти: heap.
 * Механизм: нестатический внутренний класс неявно держит this$0 -> большое поле.</p>
 *
 * <p>Ожидаемое поведение: быстрый рост при низком RPS</p>
 * <p>Ожидаемые телеметрические признаки: G1: крутой наклон; G2: концентрация на классе внутреннего класса</p>
 *
 * <p>Авторская разметка сгенерирована tools/gen_apps.py; логика сценария задаётся исключительно составом механизмов и параметрами.</p>
 */
public final class Leak005 {
    public static void main(String[] args) {
        App.run(define());
    }

    public static AppDefinition define() {
        return AppDefinition.of("LEAK_005", "leak", "heap_retention")
                .description("Inner Class Reference: крупный внешний объект 64 МиБ удерживается через this$0")
                .expected("быстрый рост при низком RPS")
                .expectedGrowthPattern("linear")
                .expectedMemoryDomain("heap")
                .expectedDetection("G1: крутой наклон; G2: концентрация на классе внутреннего класса")
                .retentionMechanism("нестатический внутренний класс неявно держит this$0 -> большое поле")
                .classificationRationale("утечка через скрытую ссылку на внешний экземпляр")
                .leakTypes("Inner Class Reference")
                .combination("single:InnerClassReference")
                .param("warehouseKiB", 5)
                .profile(GrowthProfile.constant())
                .load(20.0, 4.0)
                .seed(85L)
                .mechanism(Leaks.InnerClassReference::new)
                .build();
    }
}
