package apps.benign;

import lab.appkit.App;
import lab.appkit.AppDefinition;
import lab.appkit.GrowthProfile;
import lab.appkit.mech.Benign;

/**
 * Валидация чисел до разбора (BENIGN_059)
 *
 * <p>Тип сценария: benign; класс: benign_streaming.
 * Домен памяти: heap.
 * Механизм: валидация диапазона до разбора числа.</p>
 *
 * <p>Ожидаемое поведение: большие входы отклоняются</p>
 * <p>Ожидаемые телеметрические признаки: G1: стабильно</p>
 *
 * <p>Авторская разметка сгенерирована tools/gen_apps.py; логика сценария задаётся исключительно составом механизмов и параметрами.</p>
 */
public final class Benign059 {
    public static void main(String[] args) {
        App.run(define());
    }

    public static AppDefinition define() {
        return AppDefinition.of("BENIGN_059", "benign", "benign_streaming")
                .description("Валидация чисел до разбора")
                .expected("большие входы отклоняются")
                .expectedGrowthPattern("constant")
                .expectedMemoryDomain("heap")
                .expectedDetection("G1: стабильно")
                .retentionMechanism("валидация диапазона до разбора числа")
                .classificationRationale("большие входы отклоняются")
                .leakTypes("")
                .combination("single:NumberParseBounded")
                .param("maxExponent", 1000)
                .profile(GrowthProfile.constant())
                .load(80.0, 2.0)
                .seed(2003L)
                .mechanism(Benign.NumberParseBounded::new)
                .build();
    }
}
