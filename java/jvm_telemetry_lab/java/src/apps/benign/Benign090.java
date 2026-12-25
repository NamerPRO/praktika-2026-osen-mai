package apps.benign;

import lab.appkit.App;
import lab.appkit.AppDefinition;
import lab.appkit.GrowthProfile;
import lab.appkit.mech.Benign;

/**
 * Комбинация: батчи + churn (BENIGN_090)
 *
 * <p>Тип сценария: benign; класс: benign_streaming.
 * Домен памяти: heap.
 * Механизм: пакетная обработка с периодической очисткой + циклы интенсивных аллокаций с молодыми объектами.</p>
 *
 * <p>Ожидаемое поведение: высокий темп аллокаций при ограниченном live set</p>
 * <p>Ожидаемые телеметрические признаки: стабильно</p>
 *
 * <p>Авторская разметка сгенерирована tools/gen_apps.py; логика сценария задаётся исключительно составом механизмов и параметрами.</p>
 */
public final class Benign090 {
    public static void main(String[] args) {
        App.run(define());
    }

    public static AppDefinition define() {
        return AppDefinition.of("BENIGN_090", "benign", "benign_streaming")
                .description("Комбинация: батчи + churn")
                .expected("высокий темп аллокаций при ограниченном live set")
                .expectedGrowthPattern("fill_then_flat")
                .expectedMemoryDomain("heap")
                .expectedDetection("стабильно")
                .retentionMechanism("пакетная обработка с периодической очисткой + циклы интенсивных аллокаций с молодыми объектами")
                .classificationRationale("объём ограничен размером пакета | высокий темп аллокаций, но не рост live set")
                .leakTypes("")
                .combination("BatchProcessingClear, AllocationChurn")
                .param("batchSize", 48000)
                .param("itemKiB", 1)
                .param("objectBytes", 1024)
                .param("objects", 500)
                .profile(GrowthProfile.constant())
                .load(60.0, 4.0)
                .seed(2530L)
                .mechanism(Benign.BatchProcessingClear::new)
                .mechanism(Benign.AllocationChurn::new)
                .build();
    }
}
