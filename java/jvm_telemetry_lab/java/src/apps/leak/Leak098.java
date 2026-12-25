package apps.leak;

import lab.appkit.App;
import lab.appkit.AppDefinition;
import lab.appkit.GrowthProfile;
import lab.appkit.mech.Leaks;

/**
 * Комбинация: очередь крупных объектов + удержание входов (LEAK_098)
 *
 * <p>Тип сценария: leak; класс: unbounded_growth.
 * Домен памяти: heap.
 * Механизм: неограниченная очередь задач удерживает крупные payload + сырые входные данные накапливаются без ограничения.</p>
 *
 * <p>Ожидаемое поведение: двойное удержание крупных буферов</p>
 * <p>Ожидаемые телеметрические признаки: G1: рост; G2: кандидат — byte[] payload</p>
 *
 * <p>Авторская разметка сгенерирована tools/gen_apps.py; логика сценария задаётся исключительно составом механизмов и параметрами.</p>
 */
public final class Leak098 {
    public static void main(String[] args) {
        App.run(define());
    }

    public static AppDefinition define() {
        return AppDefinition.of("LEAK_098", "leak", "unbounded_growth")
                .description("Комбинация: очередь крупных объектов + удержание входов")
                .expected("двойное удержание крупных буферов")
                .expectedGrowthPattern("linear")
                .expectedMemoryDomain("heap")
                .expectedDetection("G1: рост; G2: кандидат — byte[] payload")
                .retentionMechanism("неограниченная очередь задач удерживает крупные payload + сырые входные данные накапливаются без ограничения")
                .classificationRationale("производитель быстрее потребителя — очередь растёт | объём памяти пропорционален накопленному входу")
                .leakTypes("Unbounded Async Queue,Input Retention")
                .combination("UnboundedAsyncQueue, InputRetention")
                .param("consumerFrac", 1.0)
                .param("consumerMs", 60)
                .param("payloadKiB", 1)
                .param("inputKiB", 1)
                .profile(GrowthProfile.constant())
                .load(40.0, 4.0)
                .seed(1666L)
                .mechanism(Leaks.UnboundedAsyncQueue::new)
                .mechanism(Leaks.InputRetention::new)
                .build();
    }
}
