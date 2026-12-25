package apps.leak;

import lab.appkit.App;
import lab.appkit.AppDefinition;
import lab.appkit.GrowthProfile;
import lab.appkit.mech.Leaks;

/**
 * Number Parse: 1E999999 разворачивается в огромную строку (LEAK_059)
 *
 * <p>Тип сценария: non_leak_transient; класс: input_burst_transient.
 * Домен памяти: heap.
 * Механизм: BigDecimal.toPlainString для 1E999999.</p>
 *
 * <p>Ожидаемое поведение: временная строка при парсинге; статическое поле перезаписывается — не накопление</p>
 * <p>Ожидаемые телеметрические признаки: G1: плоский; возможен кратковременный пик</p>
 *
 * <p>Авторская разметка сгенерирована tools/gen_apps.py; логика сценария задаётся исключительно составом механизмов и параметрами.</p>
 */
public final class Leak059 {
    public static void main(String[] args) {
        App.run(define());
    }

    public static AppDefinition define() {
        return AppDefinition.of("LEAK_059", "non_leak_transient", "input_burst_transient")
                .description("Number Parse: 1E999999 разворачивается в огромную строку")
                .expected("временная строка при парсинге; статическое поле перезаписывается — не накопление")
                .expectedGrowthPattern("bursty")
                .expectedMemoryDomain("heap")
                .expectedDetection("G1: плоский; возможен кратковременный пик")
                .retentionMechanism("BigDecimal.toPlainString для 1E999999")
                .classificationRationale("один вход порождает строку астрономической длины")
                .leakTypes("Number Parse")
                .combination("single:NumberParse")
                .param("capChars", 5000000)
                .param("exponent", 999999)
                .profile(GrowthProfile.constant())
                .load(20.0, 2.0)
                .seed(1003L)
                .mechanism(Leaks.NumberParse::new)
                .build();
    }
}
