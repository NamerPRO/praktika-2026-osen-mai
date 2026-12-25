package apps.leak;

import lab.appkit.App;
import lab.appkit.AppDefinition;
import lab.appkit.GrowthProfile;
import lab.appkit.mech.Leaks;

/**
 * XML Billion Laughs с глубокой вложенностью (LEAK_058)
 *
 * <p>Тип сценария: non_leak_transient; класс: input_burst_transient.
 * Домен памяти: heap.
 * Механизм: рекурсивное разворачивание сущностей при разборе XML.</p>
 *
 * <p>Ожидаемое поведение: пик памяти при разборе входа, затем освобождение; удерживается только счётчик — не утечка</p>
 * <p>Ожидаемые телеметрические признаки: G1: пик и возврат, без устойчивого роста</p>
 *
 * <p>Авторская разметка сгенерирована tools/gen_apps.py; логика сценария задаётся исключительно составом механизмов и параметрами.</p>
 */
public final class Leak058 {
    public static void main(String[] args) {
        App.run(define());
    }

    public static AppDefinition define() {
        return AppDefinition.of("LEAK_058", "non_leak_transient", "input_burst_transient")
                .description("XML Billion Laughs с глубокой вложенностью")
                .expected("пик памяти при разборе входа, затем освобождение; удерживается только счётчик — не утечка")
                .expectedGrowthPattern("bursty")
                .expectedMemoryDomain("heap")
                .expectedDetection("G1: пик и возврат, без устойчивого роста")
                .retentionMechanism("рекурсивное разворачивание сущностей при разборе XML")
                .classificationRationale("крошечный вход экспоненциально разворачивается в память")
                .leakTypes("XML Billion Laughs")
                .combination("single:XmlBillionLaughs")
                .param("depth", 10)
                .param("expansionCap", 30000)
                .param("leafKiB", 16)
                .param("perLevel", 12)
                .profile(GrowthProfile.bursty(10, 4, 60))
                .load(8.0, 2.0)
                .seed(986L)
                .mechanism(Leaks.XmlBillionLaughs::new)
                .build();
    }
}
