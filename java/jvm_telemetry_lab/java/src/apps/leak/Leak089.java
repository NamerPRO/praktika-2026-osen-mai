package apps.leak;

import lab.appkit.App;
import lab.appkit.AppDefinition;
import lab.appkit.GrowthProfile;
import lab.appkit.mech.Leaks;

/**
 * Result Set Leak: наборы строк не закрываются (LEAK_089)
 *
 * <p>Тип сценария: leak; класс: resource_leak.
 * Домен памяти: heap.
 * Механизм: ResultSet-подобные наборы не закрываются.</p>
 *
 * <p>Ожидаемое поведение: крупные наборы удерживаются в статическом списке</p>
 * <p>Ожидаемые телеметрические признаки: G2: кандидат — ArrayList/byte[]</p>
 *
 * <p>Авторская разметка сгенерирована tools/gen_apps.py; логика сценария задаётся исключительно составом механизмов и параметрами.</p>
 */
public final class Leak089 {
    public static void main(String[] args) {
        App.run(define());
    }

    public static AppDefinition define() {
        return AppDefinition.of("LEAK_089", "leak", "resource_leak")
                .description("Result Set Leak: наборы строк не закрываются")
                .expected("крупные наборы удерживаются в статическом списке")
                .expectedGrowthPattern("linear")
                .expectedMemoryDomain("heap")
                .expectedDetection("G2: кандидат — ArrayList/byte[]")
                .retentionMechanism("ResultSet-подобные наборы не закрываются")
                .classificationRationale("крупные наборы строк удерживаются в статическом списке")
                .leakTypes("ResultSet Leak")
                .combination("single:ResultSetLeak")
                .param("rowBytes", 512)
                .param("rows", 10000)
                .profile(GrowthProfile.constant())
                .load(30.0, 4.0)
                .seed(1513L)
                .mechanism(Leaks.ResultSetLeak::new)
                .build();
    }
}
