package apps.benign;

import lab.appkit.App;
import lab.appkit.AppDefinition;
import lab.appkit.GrowthProfile;
import lab.appkit.mech.Benign;

/**
 * Батчевая обработка с очисткой пакета (BENIGN_056)
 *
 * <p>Тип сценария: benign; класс: benign_streaming.
 * Домен памяти: heap.
 * Механизм: пакетная обработка с периодической очисткой.</p>
 *
 * <p>Ожидаемое поведение: память ограничена размером пакета</p>
 * <p>Ожидаемые телеметрические признаки: G1: пилообразный с плато</p>
 *
 * <p>Авторская разметка сгенерирована tools/gen_apps.py; логика сценария задаётся исключительно составом механизмов и параметрами.</p>
 */
public final class Benign056 {
    public static void main(String[] args) {
        App.run(define());
    }

    public static AppDefinition define() {
        return AppDefinition.of("BENIGN_056", "benign", "benign_streaming")
                .description("Батчевая обработка с очисткой пакета")
                .expected("память ограничена размером пакета")
                .expectedGrowthPattern("fill_then_flat")
                .expectedMemoryDomain("heap")
                .expectedDetection("G1: пилообразный с плато")
                .retentionMechanism("пакетная обработка с периодической очисткой")
                .classificationRationale("объём ограничен размером пакета")
                .leakTypes("")
                .combination("single:BatchProcessingClear")
                .param("batchSize", 64000)
                .param("itemKiB", 1)
                .profile(GrowthProfile.constant())
                .load(80.0, 4.0)
                .seed(1952L)
                .mechanism(Benign.BatchProcessingClear::new)
                .build();
    }
}
