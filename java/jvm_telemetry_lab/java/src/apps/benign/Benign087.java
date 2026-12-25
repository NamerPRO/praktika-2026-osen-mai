package apps.benign;

import lab.appkit.App;
import lab.appkit.AppDefinition;
import lab.appkit.GrowthProfile;
import lab.appkit.mech.Benign;

/**
 * Комбинация: пул соединений + ограниченная очередь (BENIGN_087)
 *
 * <p>Тип сценария: benign; класс: benign_pool_normal.
 * Домен памяти: native, heap.
 * Механизм: соединения берутся и возвращаются в пул + ограниченная очередь с back-pressure.</p>
 *
 * <p>Ожидаемое поведение: ресурсы ограничены</p>
 * <p>Ожидаемые телеметрические признаки: стабильно</p>
 *
 * <p>Авторская разметка сгенерирована tools/gen_apps.py; логика сценария задаётся исключительно составом механизмов и параметрами.</p>
 */
public final class Benign087 {
    public static void main(String[] args) {
        App.run(define());
    }

    public static AppDefinition define() {
        return AppDefinition.of("BENIGN_087", "benign", "benign_pool_normal")
                .description("Комбинация: пул соединений + ограниченная очередь")
                .expected("ресурсы ограничены")
                .expectedGrowthPattern("constant")
                .expectedMemoryDomain("native,heap")
                .expectedDetection("стабильно")
                .retentionMechanism("соединения берутся и возвращаются в пул + ограниченная очередь с back-pressure")
                .classificationRationale("размер пула фиксирован | глубина очереди не превышает ёмкость")
                .leakTypes("")
                .combination("ConnectionPoolNormal, BoundedQueue")
                .param("connBufferKiB", 64)
                .param("poolSize", 128)
                .param("payloadKiB", 32)
                .profile(GrowthProfile.constant())
                .load(70.0, 8.0)
                .seed(2479L)
                .mechanism(Benign.ConnectionPoolNormal::new)
                .mechanism(Benign.BoundedQueue::new)
                .build();
    }
}
