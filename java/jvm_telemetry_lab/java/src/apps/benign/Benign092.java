package apps.benign;

import lab.appkit.App;
import lab.appkit.AppDefinition;
import lab.appkit.GrowthProfile;
import lab.appkit.mech.Benign;

/**
 * Комбинация: пул прямых буферов + переиспользуемые mapped-регионы (BENIGN_092)
 *
 * <p>Тип сценария: benign; класс: benign_offheap_pool.
 * Домен памяти: offheap, native.
 * Механизм: ограниченный пул прямых буферов, возврат в пул + отображаемые регионы освобождаются при перевыделении.</p>
 *
 * <p>Ожидаемое поведение: off-heap ограничен</p>
 * <p>Ожидаемые телеметрические признаки: container: стабильно</p>
 *
 * <p>Авторская разметка сгенерирована tools/gen_apps.py; логика сценария задаётся исключительно составом механизмов и параметрами.</p>
 */
public final class Benign092 {
    public static void main(String[] args) {
        App.run(define());
    }

    public static AppDefinition define() {
        return AppDefinition.of("BENIGN_092", "benign", "benign_offheap_pool")
                .description("Комбинация: пул прямых буферов + переиспользуемые mapped-регионы")
                .expected("off-heap ограничен")
                .expectedGrowthPattern("constant")
                .expectedMemoryDomain("offheap,native")
                .expectedDetection("container: стабильно")
                .retentionMechanism("ограниченный пул прямых буферов, возврат в пул + отображаемые регионы освобождаются при перевыделении")
                .classificationRationale("объём вне кучи стабилен | активен один регион за раз")
                .leakTypes("")
                .combination("DirectBufferPool, MappedBufferReleased")
                .param("bufferMiB", 4)
                .param("poolSize", 16)
                .param("mapMiB", 8)
                .profile(GrowthProfile.constant())
                .load(50.0, 4.0)
                .seed(2564L)
                .mechanism(Benign.DirectBufferPool::new)
                .mechanism(Benign.MappedBufferReleased::new)
                .build();
    }
}
