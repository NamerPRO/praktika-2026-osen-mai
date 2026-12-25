package apps.benign;

import lab.appkit.App;
import lab.appkit.AppDefinition;
import lab.appkit.GrowthProfile;
import lab.appkit.mech.Benign;

/**
 * Комбинация: пул прямых буферов + ограниченная очередь (BENIGN_076)
 *
 * <p>Тип сценария: benign; класс: benign_offheap_pool.
 * Домен памяти: offheap, heap.
 * Механизм: ограниченный пул прямых буферов, возврат в пул + ограниченная очередь с back-pressure.</p>
 *
 * <p>Ожидаемое поведение: off-heap и очередь ограничены</p>
 * <p>Ожидаемые телеметрические признаки: стабильно</p>
 *
 * <p>Авторская разметка сгенерирована tools/gen_apps.py; логика сценария задаётся исключительно составом механизмов и параметрами.</p>
 */
public final class Benign076 {
    public static void main(String[] args) {
        App.run(define());
    }

    public static AppDefinition define() {
        return AppDefinition.of("BENIGN_076", "benign", "benign_offheap_pool")
                .description("Комбинация: пул прямых буферов + ограниченная очередь")
                .expected("off-heap и очередь ограничены")
                .expectedGrowthPattern("constant")
                .expectedMemoryDomain("offheap,heap")
                .expectedDetection("стабильно")
                .retentionMechanism("ограниченный пул прямых буферов, возврат в пул + ограниченная очередь с back-pressure")
                .classificationRationale("объём вне кучи стабилен | глубина очереди не превышает ёмкость")
                .leakTypes("")
                .combination("DirectBufferPool, BoundedQueue")
                .param("bufferMiB", 2)
                .param("poolSize", 32)
                .param("payloadKiB", 8)
                .profile(GrowthProfile.constant())
                .load(70.0, 4.0)
                .seed(2292L)
                .mechanism(Benign.DirectBufferPool::new)
                .mechanism(Benign.BoundedQueue::new)
                .build();
    }
}
