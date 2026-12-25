package apps.benign;

import lab.appkit.App;
import lab.appkit.AppDefinition;
import lab.appkit.GrowthProfile;
import lab.appkit.mech.Benign;

/**
 * Комбинация: батчи + очередь + валидация входа (BENIGN_100)
 *
 * <p>Тип сценария: benign; класс: benign_streaming.
 * Домен памяти: heap.
 * Механизм: пакетная обработка с периодической очисткой + ограниченная очередь с back-pressure + слишком большой вход отклоняется до обработки.</p>
 *
 * <p>Ожидаемое поведение: все структуры ограничены</p>
 * <p>Ожидаемые телеметрические признаки: стабильно</p>
 *
 * <p>Авторская разметка сгенерирована tools/gen_apps.py; логика сценария задаётся исключительно составом механизмов и параметрами.</p>
 */
public final class Benign100 {
    public static void main(String[] args) {
        App.run(define());
    }

    public static AppDefinition define() {
        return AppDefinition.of("BENIGN_100", "benign", "benign_streaming")
                .description("Комбинация: батчи + очередь + валидация входа")
                .expected("все структуры ограничены")
                .expectedGrowthPattern("fill_then_flat")
                .expectedMemoryDomain("heap")
                .expectedDetection("стабильно")
                .retentionMechanism("пакетная обработка с периодической очисткой + ограниченная очередь с back-pressure + слишком большой вход отклоняется до обработки")
                .classificationRationale("объём ограничен размером пакета | глубина очереди не превышает ёмкость | объём памяти ограничен валидацией")
                .leakTypes("")
                .combination("BatchProcessingClear, BoundedQueue, InputValidated")
                .param("batchSize", 48000)
                .param("itemKiB", 2)
                .param("payloadKiB", 16)
                .param("maxInputKiB", 128)
                .profile(GrowthProfile.constant())
                .load(70.0, 4.0)
                .seed(2700L)
                .mechanism(Benign.BatchProcessingClear::new)
                .mechanism(Benign.BoundedQueue::new)
                .mechanism(Benign.InputValidated::new)
                .build();
    }
}
