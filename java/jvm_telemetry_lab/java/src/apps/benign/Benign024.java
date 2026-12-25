package apps.benign;

import lab.appkit.App;
import lab.appkit.AppDefinition;
import lab.appkit.GrowthProfile;
import lab.appkit.mech.Benign;

/**
 * Интенсивный churn мелкими объектами (BENIGN_024)
 *
 * <p>Тип сценария: benign; класс: benign_churn.
 * Домен памяти: heap.
 * Механизм: циклы интенсивных аллокаций с молодыми объектами.</p>
 *
 * <p>Ожидаемое поведение: очень высокий темп аллокаций</p>
 * <p>Ожидаемые телеметрические признаки: GC_FREES_LITTLE не должен ложно срабатывать устойчиво</p>
 *
 * <p>Авторская разметка сгенерирована tools/gen_apps.py; логика сценария задаётся исключительно составом механизмов и параметрами.</p>
 */
public final class Benign024 {
    public static void main(String[] args) {
        App.run(define());
    }

    public static AppDefinition define() {
        return AppDefinition.of("BENIGN_024", "benign", "benign_churn")
                .description("Интенсивный churn мелкими объектами")
                .expected("очень высокий темп аллокаций")
                .expectedGrowthPattern("constant")
                .expectedMemoryDomain("heap")
                .expectedDetection("GC_FREES_LITTLE не должен ложно срабатывать устойчиво")
                .retentionMechanism("циклы интенсивных аллокаций с молодыми объектами")
                .classificationRationale("высокий темп аллокаций, но не рост live set")
                .leakTypes("")
                .combination("single:AllocationChurn")
                .param("objectBytes", 256)
                .param("objects", 2000)
                .profile(GrowthProfile.constant())
                .load(60.0, 4.0)
                .seed(1408L)
                .mechanism(Benign.AllocationChurn::new)
                .build();
    }
}
