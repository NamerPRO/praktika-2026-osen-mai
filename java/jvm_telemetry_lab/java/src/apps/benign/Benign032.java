package apps.benign;

import lab.appkit.App;
import lab.appkit.AppDefinition;
import lab.appkit.GrowthProfile;
import lab.appkit.mech.Benign;

/**
 * Нормальное использование прямых буферов (BENIGN_032)
 *
 * <p>Тип сценария: benign; класс: benign_offheap_pool.
 * Домен памяти: offheap.
 * Механизм: ограниченный пул прямых буферов, возврат в пул.</p>
 *
 * <p>Ожидаемое поведение: объём вне кучи стабилен</p>
 * <p>Ожидаемые телеметрические признаки: container: RSS стабилен</p>
 *
 * <p>Авторская разметка сгенерирована tools/gen_apps.py; логика сценария задаётся исключительно составом механизмов и параметрами.</p>
 */
public final class Benign032 {
    public static void main(String[] args) {
        App.run(define());
    }

    public static AppDefinition define() {
        return AppDefinition.of("BENIGN_032", "benign", "benign_offheap_pool")
                .description("Нормальное использование прямых буферов")
                .expected("объём вне кучи стабилен")
                .expectedGrowthPattern("constant")
                .expectedMemoryDomain("offheap")
                .expectedDetection("container: RSS стабилен")
                .retentionMechanism("ограниченный пул прямых буферов, возврат в пул")
                .classificationRationale("объём вне кучи стабилен")
                .leakTypes("")
                .combination("single:DirectBufferPool")
                .param("bufferMiB", 2)
                .param("poolSize", 32)
                .profile(GrowthProfile.constant())
                .load(60.0, 4.0)
                .seed(1544L)
                .mechanism(Benign.DirectBufferPool::new)
                .build();
    }
}
