package apps.benign;

import lab.appkit.App;
import lab.appkit.AppDefinition;
import lab.appkit.GrowthProfile;
import lab.appkit.mech.Benign;

/**
 * Ограниченная очередь под пачками нагрузки (BENIGN_031)
 *
 * <p>Тип сценария: benign; класс: benign_bounded_queue.
 * Домен памяти: heap.
 * Механизм: ограниченная очередь с back-pressure.</p>
 *
 * <p>Ожидаемое поведение: очередь заполняется, но не растёт неограниченно</p>
 * <p>Ожидаемые телеметрические признаки: queue depth ограничена, heap стабилен</p>
 *
 * <p>Авторская разметка сгенерирована tools/gen_apps.py; логика сценария задаётся исключительно составом механизмов и параметрами.</p>
 */
public final class Benign031 {
    public static void main(String[] args) {
        App.run(define());
    }

    public static AppDefinition define() {
        return AppDefinition.of("BENIGN_031", "benign", "benign_bounded_queue")
                .description("Ограниченная очередь под пачками нагрузки")
                .expected("очередь заполняется, но не растёт неограниченно")
                .expectedGrowthPattern("constant")
                .expectedMemoryDomain("heap")
                .expectedDetection("queue depth ограничена, heap стабилен")
                .retentionMechanism("ограниченная очередь с back-pressure")
                .classificationRationale("глубина очереди не превышает ёмкость")
                .leakTypes("")
                .combination("single:BoundedQueue")
                .param("payloadKiB", 64)
                .profile(GrowthProfile.bursty(10, 3, 60))
                .load(120.0, 4.0)
                .seed(1527L)
                .mechanism(Benign.BoundedQueue::new)
                .build();
    }
}
