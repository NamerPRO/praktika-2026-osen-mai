package apps.leak;

import lab.appkit.App;
import lab.appkit.AppDefinition;
import lab.appkit.GrowthProfile;
import lab.appkit.mech.Leaks;

/**
 * Array Resize с крупным шагом роста (LEAK_082)
 *
 * <p>Тип сценария: leak; класс: heap_retention.
 * Домен памяти: heap.
 * Механизм: старые массивы при перевыделении удерживаются.</p>
 *
 * <p>Ожидаемое поведение: быстрый рост при высокой доле удерживаемых копий</p>
 * <p>Ожидаемые телеметрические признаки: G1: крутой рост</p>
 *
 * <p>Авторская разметка сгенерирована tools/gen_apps.py; логика сценария задаётся исключительно составом механизмов и параметрами.</p>
 */
public final class Leak082 {
    public static void main(String[] args) {
        App.run(define());
    }

    public static AppDefinition define() {
        return AppDefinition.of("LEAK_082", "leak", "heap_retention")
                .description("Array Resize с крупным шагом роста")
                .expected("быстрый рост при высокой доле удерживаемых копий")
                .expectedGrowthPattern("linear")
                .expectedMemoryDomain("heap")
                .expectedDetection("G1: крутой рост")
                .retentionMechanism("старые массивы при перевыделении удерживаются")
                .classificationRationale("исторические копии массива остаются достижимыми")
                .leakTypes("Array Resize")
                .combination("single:ArrayResizeLeak")
                .param("growBytes", 262144)
                .param("oldLimit", 50000)
                .profile(GrowthProfile.constant())
                .load(60.0, 4.0)
                .seed(1394L)
                .mechanism(Leaks.ArrayResizeLeak::new)
                .build();
    }
}
