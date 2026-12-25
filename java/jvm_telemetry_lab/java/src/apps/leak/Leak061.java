package apps.leak;

import lab.appkit.App;
import lab.appkit.AppDefinition;
import lab.appkit.GrowthProfile;
import lab.appkit.mech.Leaks;

/**
 * Input Retention: сырые входные данные накапливаются (LEAK_061)
 *
 * <p>Тип сценария: leak; класс: input_driven.
 * Домен памяти: heap.
 * Механизм: сырые входные данные накапливаются без ограничения.</p>
 *
 * <p>Ожидаемое поведение: объём памяти пропорционален числу запросов</p>
 * <p>Ожидаемые телеметрические признаки: G1: рост; G2: кандидат — byte[] входов</p>
 *
 * <p>Авторская разметка сгенерирована tools/gen_apps.py; логика сценария задаётся исключительно составом механизмов и параметрами.</p>
 */
public final class Leak061 {
    public static void main(String[] args) {
        App.run(define());
    }

    public static AppDefinition define() {
        return AppDefinition.of("LEAK_061", "leak", "input_driven")
                .description("Input Retention: сырые входные данные накапливаются")
                .expected("объём памяти пропорционален числу запросов")
                .expectedGrowthPattern("linear")
                .expectedMemoryDomain("heap")
                .expectedDetection("G1: рост; G2: кандидат — byte[] входов")
                .retentionMechanism("сырые входные данные накапливаются без ограничения")
                .classificationRationale("объём памяти пропорционален накопленному входу")
                .leakTypes("Input Retention")
                .combination("single:InputRetention")
                .param("inputKiB", 64)
                .profile(GrowthProfile.constant())
                .load(50.0, 4.0)
                .seed(1037L)
                .mechanism(Leaks.InputRetention::new)
                .build();
    }
}
