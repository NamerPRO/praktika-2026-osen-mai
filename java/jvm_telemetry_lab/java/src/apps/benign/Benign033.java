package apps.benign;

import lab.appkit.App;
import lab.appkit.AppDefinition;
import lab.appkit.GrowthProfile;
import lab.appkit.mech.Benign;

/**
 * Малый пул крупных прямых буферов (BENIGN_033)
 *
 * <p>Тип сценария: benign; класс: benign_offheap_pool.
 * Домен памяти: offheap.
 * Механизм: ограниченный пул прямых буферов, возврат в пул.</p>
 *
 * <p>Ожидаемое поведение: стабильный объём off-heap</p>
 * <p>Ожидаемые телеметрические признаки: стабильно</p>
 *
 * <p>Авторская разметка сгенерирована tools/gen_apps.py; логика сценария задаётся исключительно составом механизмов и параметрами.</p>
 */
public final class Benign033 {
    public static void main(String[] args) {
        App.run(define());
    }

    public static AppDefinition define() {
        return AppDefinition.of("BENIGN_033", "benign", "benign_offheap_pool")
                .description("Малый пул крупных прямых буферов")
                .expected("стабильный объём off-heap")
                .expectedGrowthPattern("constant")
                .expectedMemoryDomain("offheap")
                .expectedDetection("стабильно")
                .retentionMechanism("ограниченный пул прямых буферов, возврат в пул")
                .classificationRationale("объём вне кучи стабилен")
                .leakTypes("")
                .combination("single:DirectBufferPool")
                .param("bufferMiB", 8)
                .param("poolSize", 8)
                .profile(GrowthProfile.constant())
                .load(50.0, 4.0)
                .seed(1561L)
                .mechanism(Benign.DirectBufferPool::new)
                .build();
    }
}
