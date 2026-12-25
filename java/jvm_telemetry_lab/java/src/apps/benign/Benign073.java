package apps.benign;

import lab.appkit.App;
import lab.appkit.AppDefinition;
import lab.appkit.GrowthProfile;
import lab.appkit.mech.Benign;

/**
 * Комбинация: ограниченный кэш + нормальный пул потоков (BENIGN_073)
 *
 * <p>Тип сценария: benign; класс: benign_bounded_cache.
 * Домен памяти: heap, threads.
 * Механизм: LRU-кэш с вытеснением по maximumSize + один управляемый пул, корректное завершение.</p>
 *
 * <p>Ожидаемое поведение: стабилизация кэша и потоков</p>
 * <p>Ожидаемые телеметрические признаки: FPR-проверка</p>
 *
 * <p>Авторская разметка сгенерирована tools/gen_apps.py; логика сценария задаётся исключительно составом механизмов и параметрами.</p>
 */
public final class Benign073 {
    public static void main(String[] args) {
        App.run(define());
    }

    public static AppDefinition define() {
        return AppDefinition.of("BENIGN_073", "benign", "benign_bounded_cache")
                .description("Комбинация: ограниченный кэш + нормальный пул потоков")
                .expected("стабилизация кэша и потоков")
                .expectedGrowthPattern("fill_then_flat")
                .expectedMemoryDomain("heap,threads")
                .expectedDetection("FPR-проверка")
                .retentionMechanism("LRU-кэш с вытеснением по maximumSize + один управляемый пул, корректное завершение")
                .classificationRationale("размер ограничен, память стабилизируется | число потоков ограничено")
                .leakTypes("")
                .combination("BoundedLruCache, ThreadPoolNormal")
                .param("keySpace", 30000)
                .param("maxEntries", 8192)
                .param("valueKiB", 16)
                .param("poolSize", 8)
                .param("taskKiB", 32)
                .profile(GrowthProfile.constant())
                .load(60.0, 8.0)
                .seed(2241L)
                .mechanism(Benign.BoundedLruCache::new)
                .mechanism(Benign.ThreadPoolNormal::new)
                .build();
    }
}
