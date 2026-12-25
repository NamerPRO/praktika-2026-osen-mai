package apps.leak;

import lab.appkit.App;
import lab.appkit.AppDefinition;
import lab.appkit.GrowthProfile;
import lab.appkit.mech.Leaks;

/**
 * Reference Queue Backlog с большим числом референсов (LEAK_070)
 *
 * <p>Тип сценария: leak; класс: heap_retention.
 * Домен памяти: heap.
 * Механизм: ReferenceQueue не вычитывается.</p>
 *
 * <p>Ожидаемое поведение: быстрый рост очереди</p>
 * <p>Ожидаемые телеметрические признаки: G1: рост; G2: WeakReference</p>
 *
 * <p>Авторская разметка сгенерирована tools/gen_apps.py; логика сценария задаётся исключительно составом механизмов и параметрами.</p>
 */
public final class Leak070 {
    public static void main(String[] args) {
        App.run(define());
    }

    public static AppDefinition define() {
        return AppDefinition.of("LEAK_070", "leak", "heap_retention")
                .description("Reference Queue Backlog с большим числом референсов")
                .expected("быстрый рост очереди")
                .expectedGrowthPattern("linear")
                .expectedMemoryDomain("heap")
                .expectedDetection("G1: рост; G2: WeakReference")
                .retentionMechanism("ReferenceQueue не вычитывается")
                .classificationRationale("референсы накапливаются, очередь растёт")
                .leakTypes("Reference Queue Backlog")
                .combination("single:ReferenceQueueBacklog")
                .param("referentBytes", 128)
                .param("refsPerRequest", 2000)
                .profile(GrowthProfile.constant())
                .load(40.0, 4.0)
                .seed(1190L)
                .mechanism(Leaks.ReferenceQueueBacklog::new)
                .build();
    }
}
