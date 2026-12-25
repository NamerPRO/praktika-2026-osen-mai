package apps.leak;

import lab.appkit.App;
import lab.appkit.AppDefinition;
import lab.appkit.GrowthProfile;
import lab.appkit.mech.Leaks;

/**
 * Unbounded Async Queue с медленным потребителем (LEAK_024)
 *
 * <p>Тип сценария: leak; класс: unbounded_growth.
 * Домен памяти: heap.
 * Механизм: неограниченная очередь задач удерживает крупные payload.</p>
 *
 * <p>Ожидаемое поведение: очередь растёт очень быстро</p>
 * <p>Ожидаемые телеметрические признаки: G1: крутой наклон; queue depth растёт в телеметрии нагрузки</p>
 *
 * <p>Авторская разметка сгенерирована tools/gen_apps.py; логика сценария задаётся исключительно составом механизмов и параметрами.</p>
 */
public final class Leak024 {
    public static void main(String[] args) {
        App.run(define());
    }

    public static AppDefinition define() {
        return AppDefinition.of("LEAK_024", "leak", "unbounded_growth")
                .description("Unbounded Async Queue с медленным потребителем")
                .expected("очередь растёт очень быстро")
                .expectedGrowthPattern("linear")
                .expectedMemoryDomain("heap")
                .expectedDetection("G1: крутой наклон; queue depth растёт в телеметрии нагрузки")
                .retentionMechanism("неограниченная очередь задач удерживает крупные payload")
                .classificationRationale("производитель быстрее потребителя — очередь растёт")
                .leakTypes("Unbounded Async Queue")
                .combination("single:UnboundedAsyncQueue")
                .param("consumerFrac", 0.1667)
                .param("consumerMs", 10)
                .param("payloadBytes", 512)
                .profile(GrowthProfile.constant())
                .load(80.0, 2.0)
                .seed(408L)
                .mechanism(Leaks.UnboundedAsyncQueue::new)
                .build();
    }
}
