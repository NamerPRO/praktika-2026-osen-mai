package apps.benign;

import lab.appkit.App;
import lab.appkit.AppDefinition;
import lab.appkit.GrowthProfile;
import lab.appkit.mech.Benign;

/**
 * Комбинация: ограниченный кэш + пул прямых буферов (BENIGN_084)
 *
 * <p>Тип сценария: benign; класс: benign_bounded_cache.
 * Домен памяти: heap, offheap.
 * Механизм: LRU-кэш с вытеснением по maximumSize + ограниченный пул прямых буферов, возврат в пул.</p>
 *
 * <p>Ожидаемое поведение: heap и off-heap ограничены</p>
 * <p>Ожидаемые телеметрические признаки: стабильно</p>
 *
 * <p>Авторская разметка сгенерирована tools/gen_apps.py; логика сценария задаётся исключительно составом механизмов и параметрами.</p>
 */
public final class Benign084 {
    public static void main(String[] args) {
        App.run(define());
    }

    public static AppDefinition define() {
        return AppDefinition.of("BENIGN_084", "benign", "benign_bounded_cache")
                .description("Комбинация: ограниченный кэш + пул прямых буферов")
                .expected("heap и off-heap ограничены")
                .expectedGrowthPattern("fill_then_flat")
                .expectedMemoryDomain("heap,offheap")
                .expectedDetection("стабильно")
                .retentionMechanism("LRU-кэш с вытеснением по maximumSize + ограниченный пул прямых буферов, возврат в пул")
                .classificationRationale("размер ограничен, память стабилизируется | объём вне кучи стабилен")
                .leakTypes("")
                .combination("BoundedLruCache, DirectBufferPool")
                .param("keySpace", 20000)
                .param("maxEntries", 4096)
                .param("valueKiB", 32)
                .param("bufferMiB", 4)
                .param("poolSize", 16)
                .profile(GrowthProfile.constant())
                .load(60.0, 4.0)
                .seed(2428L)
                .mechanism(Benign.BoundedLruCache::new)
                .mechanism(Benign.DirectBufferPool::new)
                .build();
    }
}
