package apps.leak;

import lab.appkit.App;
import lab.appkit.AppDefinition;
import lab.appkit.GrowthProfile;
import lab.appkit.mech.Leaks;

/**
 * Input Retention с крупными входами (LEAK_062)
 *
 * <p>Тип сценария: leak; класс: input_driven.
 * Домен памяти: heap.
 * Механизм: сырые входные данные накапливаются без ограничения.</p>
 *
 * <p>Ожидаемое поведение: быстрый рост</p>
 * <p>Ожидаемые телеметрические признаки: G1: крутой наклон</p>
 *
 * <p>Авторская разметка сгенерирована tools/gen_apps.py; логика сценария задаётся исключительно составом механизмов и параметрами.</p>
 */
public final class Leak062 {
    public static void main(String[] args) {
        App.run(define());
    }

    public static AppDefinition define() {
        return AppDefinition.of("LEAK_062", "leak", "input_driven")
                .description("Input Retention с крупными входами")
                .expected("быстрый рост")
                .expectedGrowthPattern("linear")
                .expectedMemoryDomain("heap")
                .expectedDetection("G1: крутой наклон")
                .retentionMechanism("сырые входные данные накапливаются без ограничения")
                .classificationRationale("объём памяти пропорционален накопленному входу")
                .leakTypes("Input Retention")
                .combination("single:InputRetention")
                .param("inputKiB", 256)
                .profile(GrowthProfile.constant())
                .load(30.0, 4.0)
                .seed(1054L)
                .mechanism(Leaks.InputRetention::new)
                .build();
    }
}
