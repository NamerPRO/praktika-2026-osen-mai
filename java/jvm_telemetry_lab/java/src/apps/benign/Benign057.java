package apps.benign;

import lab.appkit.App;
import lab.appkit.AppDefinition;
import lab.appkit.GrowthProfile;
import lab.appkit.mech.Benign;

/**
 * Батч с крупными элементами (BENIGN_057)
 *
 * <p>Тип сценария: benign; класс: benign_streaming.
 * Домен памяти: heap.
 * Механизм: пакетная обработка с периодической очисткой.</p>
 *
 * <p>Ожидаемое поведение: объём ограничен размером пакета</p>
 * <p>Ожидаемые телеметрические признаки: стабильно</p>
 *
 * <p>Авторская разметка сгенерирована tools/gen_apps.py; логика сценария задаётся исключительно составом механизмов и параметрами.</p>
 */
public final class Benign057 {
    public static void main(String[] args) {
        App.run(define());
    }

    public static AppDefinition define() {
        return AppDefinition.of("BENIGN_057", "benign", "benign_streaming")
                .description("Батч с крупными элементами")
                .expected("объём ограничен размером пакета")
                .expectedGrowthPattern("fill_then_flat")
                .expectedMemoryDomain("heap")
                .expectedDetection("стабильно")
                .retentionMechanism("пакетная обработка с периодической очисткой")
                .classificationRationale("объём ограничен размером пакета")
                .leakTypes("")
                .combination("single:BatchProcessingClear")
                .param("batchSize", 16000)
                .param("itemKiB", 4)
                .profile(GrowthProfile.constant())
                .load(60.0, 4.0)
                .seed(1969L)
                .mechanism(Benign.BatchProcessingClear::new)
                .build();
    }
}
