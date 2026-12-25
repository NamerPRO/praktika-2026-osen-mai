package apps.benign;

import lab.appkit.App;
import lab.appkit.AppDefinition;
import lab.appkit.GrowthProfile;
import lab.appkit.mech.Benign;

/**
 * Ограниченная очередь с back-pressure (BENIGN_030)
 *
 * <p>Тип сценария: benign; класс: benign_bounded_queue.
 * Домен памяти: heap.
 * Механизм: ограниченная очередь с back-pressure.</p>
 *
 * <p>Ожидаемое поведение: глубина очереди не превышает ёмкость</p>
 * <p>Ожидаемые телеметрические признаки: queue depth ограничена</p>
 *
 * <p>Авторская разметка сгенерирована tools/gen_apps.py; логика сценария задаётся исключительно составом механизмов и параметрами.</p>
 */
public final class Benign030 {
    public static void main(String[] args) {
        App.run(define());
    }

    public static AppDefinition define() {
        return AppDefinition.of("BENIGN_030", "benign", "benign_bounded_queue")
                .description("Ограниченная очередь с back-pressure")
                .expected("глубина очереди не превышает ёмкость")
                .expectedGrowthPattern("constant")
                .expectedMemoryDomain("heap")
                .expectedDetection("queue depth ограничена")
                .retentionMechanism("ограниченная очередь с back-pressure")
                .classificationRationale("глубина очереди не превышает ёмкость")
                .leakTypes("")
                .combination("single:BoundedQueue")
                .param("payloadKiB", 8)
                .profile(GrowthProfile.constant())
                .load(100.0, 4.0)
                .seed(1510L)
                .mechanism(Benign.BoundedQueue::new)
                .build();
    }
}
