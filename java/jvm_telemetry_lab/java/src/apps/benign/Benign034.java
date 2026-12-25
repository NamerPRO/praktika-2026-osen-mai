package apps.benign;

import lab.appkit.App;
import lab.appkit.AppDefinition;
import lab.appkit.GrowthProfile;
import lab.appkit.mech.Benign;

/**
 * Большой пул мелких прямых буферов (BENIGN_034)
 *
 * <p>Тип сценария: benign; класс: benign_offheap_pool.
 * Домен памяти: offheap.
 * Механизм: ограниченный пул прямых буферов, возврат в пул.</p>
 *
 * <p>Ожидаемое поведение: стабильный объём off-heap, много буферов</p>
 * <p>Ожидаемые телеметрические признаки: BufferPool count стабилен</p>
 *
 * <p>Авторская разметка сгенерирована tools/gen_apps.py; логика сценария задаётся исключительно составом механизмов и параметрами.</p>
 */
public final class Benign034 {
    public static void main(String[] args) {
        App.run(define());
    }

    public static AppDefinition define() {
        return AppDefinition.of("BENIGN_034", "benign", "benign_offheap_pool")
                .description("Большой пул мелких прямых буферов")
                .expected("стабильный объём off-heap, много буферов")
                .expectedGrowthPattern("constant")
                .expectedMemoryDomain("offheap")
                .expectedDetection("BufferPool count стабилен")
                .retentionMechanism("ограниченный пул прямых буферов, возврат в пул")
                .classificationRationale("объём вне кучи стабилен")
                .leakTypes("")
                .combination("single:DirectBufferPool")
                .param("bufferMiB", 1)
                .param("poolSize", 128)
                .profile(GrowthProfile.constant())
                .load(80.0, 4.0)
                .seed(1578L)
                .mechanism(Benign.DirectBufferPool::new)
                .build();
    }
}
