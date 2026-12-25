package apps.leak;

import lab.appkit.App;
import lab.appkit.AppDefinition;
import lab.appkit.GrowthProfile;
import lab.appkit.mech.Leaks;

/**
 * Number Parse с меньшей экспонентой (LEAK_060)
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
public final class Leak060 {
    public static void main(String[] args) {
        App.run(define());
    }

    public static AppDefinition define() {
        return AppDefinition.of("LEAK_060", "non_leak_transient", "input_burst_transient")
                .description("Number Parse с меньшей экспонентой")
                .expected("временная строка при парсинге; статическое поле перезаписывается — не накопление")
                .expectedGrowthPattern("bursty")
                .expectedMemoryDomain("heap")
                .expectedDetection("G1: плоский; возможен кратковременный пик")
                .retentionMechanism("BigDecimal.toPlainString для 1E999999")
                .classificationRationale("один вход порождает строку астрономической длины")
                .leakTypes("Number Parse")
                .combination("single:NumberParse")
                .param("capChars", 1000000)
                .param("exponent", 100000)
                .profile(GrowthProfile.constant())
                .load(40.0, 2.0)
                .seed(1020L)
                .mechanism(Leaks.NumberParse::new)
                .build();
    }
}
