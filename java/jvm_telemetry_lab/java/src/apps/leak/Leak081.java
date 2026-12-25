package apps.leak;

import lab.appkit.App;
import lab.appkit.AppDefinition;
import lab.appkit.GrowthProfile;
import lab.appkit.mech.Leaks;

/**
 * Array Resize: старые массивы удерживаются при перевыделении (LEAK_081)
 *
 * <p>Тип сценария: leak; класс: heap_retention.
 * Домен памяти: heap.
 * Механизм: старые массивы при перевыделении удерживаются.</p>
 *
 * <p>Ожидаемое поведение: каждая итерация оставляет предыдущий массив</p>
 * <p>Ожидаемые телеметрические признаки: G2: кандидат — byte[] исторических массивов</p>
 *
 * <p>Авторская разметка сгенерирована tools/gen_apps.py; логика сценария задаётся исключительно составом механизмов и параметрами.</p>
 */
public final class Leak081 {
    public static void main(String[] args) {
        App.run(define());
    }

    public static AppDefinition define() {
        return AppDefinition.of("LEAK_081", "leak", "heap_retention")
                .description("Array Resize: старые массивы удерживаются при перевыделении")
                .expected("каждая итерация оставляет предыдущий массив")
                .expectedGrowthPattern("linear")
                .expectedMemoryDomain("heap")
                .expectedDetection("G2: кандидат — byte[] исторических массивов")
                .retentionMechanism("старые массивы при перевыделении удерживаются")
                .classificationRationale("исторические копии массива остаются достижимыми")
                .leakTypes("Array Resize")
                .combination("single:ArrayResizeLeak")
                .param("growBytes", 65536)
                .param("oldLimit", 100000)
                .profile(GrowthProfile.constant())
                .load(100.0, 4.0)
                .seed(1377L)
                .mechanism(Leaks.ArrayResizeLeak::new)
                .build();
    }
}
