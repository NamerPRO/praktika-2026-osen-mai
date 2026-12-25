package apps.benign;

import lab.appkit.App;
import lab.appkit.AppDefinition;
import lab.appkit.GrowthProfile;
import lab.appkit.mech.Benign;

/**
 * Циклы интенсивных аллокаций (BENIGN_023)
 *
 * <p>Тип сценария: benign; класс: benign_churn.
 * Домен памяти: heap.
 * Механизм: циклы интенсивных аллокаций с молодыми объектами.</p>
 *
 * <p>Ожидаемое поведение: высокий темп аллокаций, live set стабилен</p>
 * <p>Ожидаемые телеметрические признаки: G1: наклон ~0 при высоком alloc rate</p>
 *
 * <p>Авторская разметка сгенерирована tools/gen_apps.py; логика сценария задаётся исключительно составом механизмов и параметрами.</p>
 */
public final class Benign023 {
    public static void main(String[] args) {
        App.run(define());
    }

    public static AppDefinition define() {
        return AppDefinition.of("BENIGN_023", "benign", "benign_churn")
                .description("Циклы интенсивных аллокаций")
                .expected("высокий темп аллокаций, live set стабилен")
                .expectedGrowthPattern("constant")
                .expectedMemoryDomain("heap")
                .expectedDetection("G1: наклон ~0 при высоком alloc rate")
                .retentionMechanism("циклы интенсивных аллокаций с молодыми объектами")
                .classificationRationale("высокий темп аллокаций, но не рост live set")
                .leakTypes("")
                .combination("single:AllocationChurn")
                .param("objectBytes", 2048)
                .param("objects", 200)
                .profile(GrowthProfile.constant())
                .load(80.0, 4.0)
                .seed(1391L)
                .mechanism(Benign.AllocationChurn::new)
                .build();
    }
}
