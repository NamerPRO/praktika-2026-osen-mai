package apps.leak;

import lab.appkit.App;
import lab.appkit.AppDefinition;
import lab.appkit.GrowthProfile;
import lab.appkit.mech.Leaks;

/**
 * XML Billion Laughs: рекурсивное разворачивание сущностей (LEAK_057)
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
public final class Leak057 {
    public static void main(String[] args) {
        App.run(define());
    }

    public static AppDefinition define() {
        return AppDefinition.of("LEAK_057", "non_leak_transient", "input_burst_transient")
                .description("XML Billion Laughs: рекурсивное разворачивание сущностей")
                .expected("пик памяти при разборе входа, затем освобождение; удерживается только счётчик — не утечка")
                .expectedGrowthPattern("bursty")
                .expectedMemoryDomain("heap")
                .expectedDetection("G1: пик и возврат, без устойчивого роста")
                .retentionMechanism("рекурсивное разворачивание сущностей при разборе XML")
                .classificationRationale("крошечный вход экспоненциально разворачивается в память")
                .leakTypes("XML Billion Laughs")
                .combination("single:XmlBillionLaughs")
                .param("depth", 8)
                .param("expansionCap", 20000)
                .param("leafKiB", 32)
                .param("perLevel", 10)
                .profile(GrowthProfile.constant())
                .load(10.0, 2.0)
                .seed(969L)
                .mechanism(Leaks.XmlBillionLaughs::new)
                .build();
    }
}
