package apps.benign;

import lab.appkit.App;
import lab.appkit.AppDefinition;
import lab.appkit.GrowthProfile;
import lab.appkit.mech.Benign;

/**
 * Комбинация: пул соединений + прямые буферы + очередь (BENIGN_095)
 *
 * <p>Тип сценария: benign; класс: benign_pool_normal.
 * Домен памяти: native, offheap, heap.
 * Механизм: соединения берутся и возвращаются в пул + ограниченный пул прямых буферов, возврат в пул + ограниченная очередь с back-pressure.</p>
 *
 * <p>Ожидаемое поведение: все ресурсы ограничены</p>
 * <p>Ожидаемые телеметрические признаки: стабильно</p>
 *
 * <p>Авторская разметка сгенерирована tools/gen_apps.py; логика сценария задаётся исключительно составом механизмов и параметрами.</p>
 */
public final class Benign095 {
    public static void main(String[] args) {
        App.run(define());
    }

    public static AppDefinition define() {
        return AppDefinition.of("BENIGN_095", "benign", "benign_pool_normal")
                .description("Комбинация: пул соединений + прямые буферы + очередь")
                .expected("все ресурсы ограничены")
                .expectedGrowthPattern("constant")
                .expectedMemoryDomain("native,offheap,heap")
                .expectedDetection("стабильно")
                .retentionMechanism("соединения берутся и возвращаются в пул + ограниченный пул прямых буферов, возврат в пул + ограниченная очередь с back-pressure")
                .classificationRationale("размер пула фиксирован | объём вне кучи стабилен | глубина очереди не превышает ёмкость")
                .leakTypes("")
                .combination("ConnectionPoolNormal, DirectBufferPool, BoundedQueue")
                .param("connBufferKiB", 64)
                .param("poolSize", 64)
                .param("bufferMiB", 2)
                .param("poolSize", 16)
                .param("payloadKiB", 16)
                .profile(GrowthProfile.constant())
                .load(70.0, 8.0)
                .seed(2615L)
                .mechanism(Benign.ConnectionPoolNormal::new)
                .mechanism(Benign.DirectBufferPool::new)
                .mechanism(Benign.BoundedQueue::new)
                .build();
    }
}
