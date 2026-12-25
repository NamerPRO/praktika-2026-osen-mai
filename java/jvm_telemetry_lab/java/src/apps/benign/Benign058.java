package apps.benign;

import lab.appkit.App;
import lab.appkit.AppDefinition;
import lab.appkit.GrowthProfile;
import lab.appkit.mech.Benign;

/**
 * Большой период пакета (BENIGN_058)
 *
 * <p>Тип сценария: benign; класс: benign_streaming.
 * Домен памяти: heap.
 * Механизм: пакетная обработка с периодической очисткой.</p>
 *
 * <p>Ожидаемое поведение: длинные пилообразные циклы с ограниченным максимумом</p>
 * <p>Ожидаемые телеметрические признаки: G1: периодичность с плато</p>
 *
 * <p>Авторская разметка сгенерирована tools/gen_apps.py; логика сценария задаётся исключительно составом механизмов и параметрами.</p>
 */
public final class Benign058 {
    public static void main(String[] args) {
        App.run(define());
    }

    public static AppDefinition define() {
        return AppDefinition.of("BENIGN_058", "benign", "benign_streaming")
                .description("Большой период пакета")
                .expected("длинные пилообразные циклы с ограниченным максимумом")
                .expectedGrowthPattern("fill_then_flat")
                .expectedMemoryDomain("heap")
                .expectedDetection("G1: периодичность с плато")
                .retentionMechanism("пакетная обработка с периодической очисткой")
                .classificationRationale("объём ограничен размером пакета")
                .leakTypes("")
                .combination("single:BatchProcessingClear")
                .param("batchSize", 250000)
                .param("itemKiB", 1)
                .profile(GrowthProfile.constant())
                .load(40.0, 4.0)
                .seed(1986L)
                .mechanism(Benign.BatchProcessingClear::new)
                .build();
    }
}
