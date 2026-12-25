package apps.leak;

import lab.appkit.App;
import lab.appkit.AppDefinition;
import lab.appkit.GrowthProfile;
import lab.appkit.mech.Leaks;

/**
 * Inner Class Reference: нестатический внутренний класс удерживает this$0 с большим каталогом (LEAK_004)
 *
 * <p>Тип сценария: leak; класс: heap_retention.
 * Домен памяти: heap.
 * Механизм: нестатический внутренний класс неявно держит this$0 -> большое поле.</p>
 *
 * <p>Ожидаемое поведение: каждый запрос оставляет Picker, удерживающий 32 МиБ Warehouse</p>
 * <p>Ожидаемые телеметрические признаки: G1 + G2: кандидат — Picker; удержание через неявную ссылку</p>
 *
 * <p>Авторская разметка сгенерирована tools/gen_apps.py; логика сценария задаётся исключительно составом механизмов и параметрами.</p>
 */
public final class Leak004 {
    public static void main(String[] args) {
        App.run(define());
    }

    public static AppDefinition define() {
        return AppDefinition.of("LEAK_004", "leak", "heap_retention")
                .description("Inner Class Reference: нестатический внутренний класс удерживает this$0 с большим каталогом")
                .expected("каждый запрос оставляет Picker, удерживающий 32 МиБ Warehouse")
                .expectedGrowthPattern("linear")
                .expectedMemoryDomain("heap")
                .expectedDetection("G1 + G2: кандидат — Picker; удержание через неявную ссылку")
                .retentionMechanism("нестатический внутренний класс неявно держит this$0 -> большое поле")
                .classificationRationale("утечка через скрытую ссылку на внешний экземпляр")
                .leakTypes("Inner Class Reference")
                .combination("single:InnerClassReference")
                .param("warehouseKiB", 6)
                .profile(GrowthProfile.constant())
                .load(30.0, 6.0)
                .seed(68L)
                .mechanism(Leaks.InnerClassReference::new)
                .build();
    }
}
