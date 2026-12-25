package apps.leak;

import lab.appkit.App;
import lab.appkit.AppDefinition;
import lab.appkit.GrowthProfile;
import lab.appkit.mech.Leaks;

/**
 * Unbounded Async Queue: производитель быстрее потребителя (LEAK_023)
 *
 * <p>Тип сценария: leak; класс: unbounded_growth.
 * Домен памяти: heap.
 * Механизм: неограниченная очередь задач удерживает крупные payload.</p>
 *
 * <p>Ожидаемое поведение: крупные payload накапливаются в очереди</p>
 * <p>Ожидаемые телеметрические признаки: G1: рост; G2: кандидат — byte[] payload</p>
 *
 * <p>Авторская разметка сгенерирована tools/gen_apps.py; логика сценария задаётся исключительно составом механизмов и параметрами.</p>
 */
public final class Leak023 {
    public static void main(String[] args) {
        App.run(define());
    }

    public static AppDefinition define() {
        return AppDefinition.of("LEAK_023", "leak", "unbounded_growth")
                .description("Unbounded Async Queue: производитель быстрее потребителя")
                .expected("крупные payload накапливаются в очереди")
                .expectedGrowthPattern("linear")
                .expectedMemoryDomain("heap")
                .expectedDetection("G1: рост; G2: кандидат — byte[] payload")
                .retentionMechanism("неограниченная очередь задач удерживает крупные payload")
                .classificationRationale("производитель быстрее потребителя — очередь растёт")
                .leakTypes("Unbounded Async Queue")
                .combination("single:UnboundedAsyncQueue")
                .param("consumerFrac", 1.0)
                .param("consumerMs", 75)
                .param("payloadKiB", 32)
                .profile(GrowthProfile.constant())
                .load(30.0, 2.0)
                .seed(391L)
                .mechanism(Leaks.UnboundedAsyncQueue::new)
                .build();
    }
}
