package apps.benign;

import lab.appkit.App;
import lab.appkit.AppDefinition;
import lab.appkit.GrowthProfile;
import lab.appkit.mech.Benign;

/**
 * Комбинация: батчи + очищаемый ThreadLocal (BENIGN_080)
 *
 * <p>Тип сценария: benign; класс: benign_streaming.
 * Домен памяти: heap.
 * Механизм: пакетная обработка с периодической очисткой + ThreadLocal очищается через remove() в finally.</p>
 *
 * <p>Ожидаемое поведение: память ограничена размером пакета и очищается</p>
 * <p>Ожидаемые телеметрические признаки: стабильно</p>
 *
 * <p>Авторская разметка сгенерирована tools/gen_apps.py; логика сценария задаётся исключительно составом механизмов и параметрами.</p>
 */
public final class Benign080 {
    public static void main(String[] args) {
        App.run(define());
    }

    public static AppDefinition define() {
        return AppDefinition.of("BENIGN_080", "benign", "benign_streaming")
                .description("Комбинация: батчи + очищаемый ThreadLocal")
                .expected("память ограничена размером пакета и очищается")
                .expectedGrowthPattern("fill_then_flat")
                .expectedMemoryDomain("heap")
                .expectedDetection("стабильно")
                .retentionMechanism("пакетная обработка с периодической очисткой + ThreadLocal очищается через remove() в finally")
                .classificationRationale("объём ограничен размером пакета | контекст не остаётся на потоке")
                .leakTypes("")
                .combination("BatchProcessingClear, ThreadLocalRemoved")
                .param("batchSize", 32000)
                .param("itemKiB", 2)
                .param("contextKiB", 64)
                .profile(GrowthProfile.constant())
                .load(60.0, 8.0)
                .seed(2360L)
                .mechanism(Benign.BatchProcessingClear::new)
                .mechanism(Benign.ThreadLocalRemoved::new)
                .build();
    }
}
