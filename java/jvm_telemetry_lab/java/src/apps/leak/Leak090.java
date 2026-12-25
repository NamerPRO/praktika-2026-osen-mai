package apps.leak;

import lab.appkit.App;
import lab.appkit.AppDefinition;
import lab.appkit.GrowthProfile;
import lab.appkit.mech.Leaks;

/**
 * Result Set Leak с большим числом строк (LEAK_090)
 *
 * <p>Тип сценария: leak; класс: resource_leak.
 * Домен памяти: heap.
 * Механизм: ResultSet-подобные наборы не закрываются.</p>
 *
 * <p>Ожидаемое поведение: быстрое накопление строк</p>
 * <p>Ожидаемые телеметрические признаки: G1: крутой рост</p>
 *
 * <p>Авторская разметка сгенерирована tools/gen_apps.py; логика сценария задаётся исключительно составом механизмов и параметрами.</p>
 */
public final class Leak090 {
    public static void main(String[] args) {
        App.run(define());
    }

    public static AppDefinition define() {
        return AppDefinition.of("LEAK_090", "leak", "resource_leak")
                .description("Result Set Leak с большим числом строк")
                .expected("быстрое накопление строк")
                .expectedGrowthPattern("linear")
                .expectedMemoryDomain("heap")
                .expectedDetection("G1: крутой рост")
                .retentionMechanism("ResultSet-подобные наборы не закрываются")
                .classificationRationale("крупные наборы строк удерживаются в статическом списке")
                .leakTypes("ResultSet Leak")
                .combination("single:ResultSetLeak")
                .param("rowBytes", 128)
                .param("rows", 50000)
                .profile(GrowthProfile.constant())
                .load(20.0, 4.0)
                .seed(1530L)
                .mechanism(Leaks.ResultSetLeak::new)
                .build();
    }
}
