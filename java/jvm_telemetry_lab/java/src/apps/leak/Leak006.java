package apps.leak;

import lab.appkit.App;
import lab.appkit.AppDefinition;
import lab.appkit.GrowthProfile;
import lab.appkit.mech.Leaks;

/**
 * Inner Class Reference с постепенным разгоном нагрузки (LEAK_006)
 *
 * <p>Тип сценария: leak; класс: heap_retention.
 * Домен памяти: heap.
 * Механизм: нестатический внутренний класс неявно держит this$0 -> большое поле.</p>
 *
 * <p>Ожидаемое поведение: рост ускоряется вместе с RPS, но базовый уровень после GC тоже растёт</p>
 * <p>Ожидаемые телеметрические признаки: проверка сопоставления окон по нагрузке (matched load)</p>
 *
 * <p>Авторская разметка сгенерирована tools/gen_apps.py; логика сценария задаётся исключительно составом механизмов и параметрами.</p>
 */
public final class Leak006 {
    public static void main(String[] args) {
        App.run(define());
    }

    public static AppDefinition define() {
        return AppDefinition.of("LEAK_006", "leak", "heap_retention")
                .description("Inner Class Reference с постепенным разгоном нагрузки")
                .expected("рост ускоряется вместе с RPS, но базовый уровень после GC тоже растёт")
                .expectedGrowthPattern("linear")
                .expectedMemoryDomain("heap")
                .expectedDetection("проверка сопоставления окон по нагрузке (matched load)")
                .retentionMechanism("нестатический внутренний класс неявно держит this$0 -> большое поле")
                .classificationRationale("утечка через скрытую ссылку на внешний экземпляр")
                .leakTypes("Inner Class Reference")
                .combination("single:InnerClassReference")
                .param("warehouseBytes", 224)
                .profile(GrowthProfile.linear(0.005))
                .load(40.0, 8.0)
                .seed(102L)
                .mechanism(Leaks.InnerClassReference::new)
                .build();
    }
}
