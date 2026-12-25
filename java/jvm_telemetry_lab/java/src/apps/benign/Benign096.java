package apps.benign;

import lab.appkit.App;
import lab.appkit.AppDefinition;
import lab.appkit.GrowthProfile;
import lab.appkit.mech.Benign;

/**
 * Комбинация: прогрев + кэш + пул потоков (BENIGN_096)
 *
 * <p>Тип сценария: benign; класс: benign_warmup.
 * Домен памяти: heap, threads.
 * Механизм: интенсивный прогрев с последующей стабилизацией + LRU-кэш с вытеснением по maximumSize + один управляемый пул, корректное завершение.</p>
 *
 * <p>Ожидаемое поведение: прогрев и заполнение, затем плато</p>
 * <p>Ожидаемые телеметрические признаки: FPR-проверка</p>
 *
 * <p>Авторская разметка сгенерирована tools/gen_apps.py; логика сценария задаётся исключительно составом механизмов и параметрами.</p>
 */
public final class Benign096 {
    public static void main(String[] args) {
        App.run(define());
    }

    public static AppDefinition define() {
        return AppDefinition.of("BENIGN_096", "benign", "benign_warmup")
                .description("Комбинация: прогрев + кэш + пул потоков")
                .expected("прогрев и заполнение, затем плато")
                .expectedGrowthPattern("warmup_fill_flat")
                .expectedMemoryDomain("heap,threads")
                .expectedDetection("FPR-проверка")
                .retentionMechanism("интенсивный прогрев с последующей стабилизацией + LRU-кэш с вытеснением по maximumSize + один управляемый пул, корректное завершение")
                .classificationRationale("рост только в прогрев, затем плато | размер ограничен, память стабилизируется | число потоков ограничено")
                .leakTypes("")
                .combination("WarmupThenStable, BoundedLruCache, ThreadPoolNormal")
                .param("stableKiB", 4)
                .param("warmKiB", 256)
                .param("warmupSec", 25)
                .param("keySpace", 30000)
                .param("maxEntries", 8192)
                .param("valueKiB", 16)
                .param("poolSize", 8)
                .param("taskKiB", 16)
                .profile(GrowthProfile.constant())
                .load(60.0, 8.0)
                .seed(2632L)
                .mechanism(Benign.WarmupThenStable::new)
                .mechanism(Benign.BoundedLruCache::new)
                .mechanism(Benign.ThreadPoolNormal::new)
                .build();
    }
}
