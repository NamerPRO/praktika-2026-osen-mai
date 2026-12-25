package apps.benign;

import lab.appkit.App;
import lab.appkit.AppDefinition;
import lab.appkit.GrowthProfile;
import lab.appkit.mech.Benign;

/**
 * Строгая валидация чисел (BENIGN_060)
 *
 * <p>Тип сценария: benign; класс: benign_streaming.
 * Домен памяти: heap.
 * Механизм: валидация диапазона до разбора числа.</p>
 *
 * <p>Ожидаемое поведение: почти все большие входы отклоняются</p>
 * <p>Ожидаемые телеметрические признаки: стабильно</p>
 *
 * <p>Авторская разметка сгенерирована tools/gen_apps.py; логика сценария задаётся исключительно составом механизмов и параметрами.</p>
 */
public final class Benign060 {
    public static void main(String[] args) {
        App.run(define());
    }

    public static AppDefinition define() {
        return AppDefinition.of("BENIGN_060", "benign", "benign_streaming")
                .description("Строгая валидация чисел")
                .expected("почти все большие входы отклоняются")
                .expectedGrowthPattern("constant")
                .expectedMemoryDomain("heap")
                .expectedDetection("стабильно")
                .retentionMechanism("валидация диапазона до разбора числа")
                .classificationRationale("большие входы отклоняются")
                .leakTypes("")
                .combination("single:NumberParseBounded")
                .param("maxExponent", 100)
                .profile(GrowthProfile.constant())
                .load(60.0, 2.0)
                .seed(2020L)
                .mechanism(Benign.NumberParseBounded::new)
                .build();
    }
}
