package apps.leak;

import lab.appkit.App;
import lab.appkit.AppDefinition;
import lab.appkit.GrowthProfile;
import lab.appkit.mech.Leaks;

/**
 * Reference Queue Backlog: ReferenceQueue не вычитывается (LEAK_069)
 *
 * <p>Тип сценария: leak; класс: heap_retention.
 * Домен памяти: heap.
 * Механизм: ReferenceQueue не вычитывается.</p>
 *
 * <p>Ожидаемое поведение: референсы накапливаются, очередь растёт</p>
 * <p>Ожидаемые телеметрические признаки: G2: кандидат — WeakReference</p>
 *
 * <p>Авторская разметка сгенерирована tools/gen_apps.py; логика сценария задаётся исключительно составом механизмов и параметрами.</p>
 */
public final class Leak069 {
    public static void main(String[] args) {
        App.run(define());
    }

    public static AppDefinition define() {
        return AppDefinition.of("LEAK_069", "leak", "heap_retention")
                .description("Reference Queue Backlog: ReferenceQueue не вычитывается")
                .expected("референсы накапливаются, очередь растёт")
                .expectedGrowthPattern("linear")
                .expectedMemoryDomain("heap")
                .expectedDetection("G2: кандидат — WeakReference")
                .retentionMechanism("ReferenceQueue не вычитывается")
                .classificationRationale("референсы накапливаются, очередь растёт")
                .leakTypes("Reference Queue Backlog")
                .combination("single:ReferenceQueueBacklog")
                .param("referentBytes", 256)
                .param("refsPerRequest", 500)
                .profile(GrowthProfile.constant())
                .load(60.0, 4.0)
                .seed(1173L)
                .mechanism(Leaks.ReferenceQueueBacklog::new)
                .build();
    }
}
