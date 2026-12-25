package apps.benign;

import lab.appkit.App;
import lab.appkit.AppDefinition;
import lab.appkit.GrowthProfile;
import lab.appkit.mech.Benign;

/**
 * Комбинация: прогрев + ограниченный кэш (BENIGN_072)
 *
 * <p>Тип сценария: benign; класс: benign_warmup.
 * Домен памяти: heap.
 * Механизм: интенсивный прогрев с последующей стабилизацией + LRU-кэш с вытеснением по maximumSize.</p>
 *
 * <p>Ожидаемое поведение: рост во время прогрева и заполнения, затем плато</p>
 * <p>Ожидаемые телеметрические признаки: G1: ранний рост, затем плато; не утечка</p>
 *
 * <p>Авторская разметка сгенерирована tools/gen_apps.py; логика сценария задаётся исключительно составом механизмов и параметрами.</p>
 */
public final class Benign072 {
    public static void main(String[] args) {
        App.run(define());
    }

    public static AppDefinition define() {
        return AppDefinition.of("BENIGN_072", "benign", "benign_warmup")
                .description("Комбинация: прогрев + ограниченный кэш")
                .expected("рост во время прогрева и заполнения, затем плато")
                .expectedGrowthPattern("warmup_fill_flat")
                .expectedMemoryDomain("heap")
                .expectedDetection("G1: ранний рост, затем плато; не утечка")
                .retentionMechanism("интенсивный прогрев с последующей стабилизацией + LRU-кэш с вытеснением по maximumSize")
                .classificationRationale("рост только в прогрев, затем плато | размер ограничен, память стабилизируется")
                .leakTypes("")
                .combination("WarmupThenStable, BoundedLruCache")
                .param("stableKiB", 4)
                .param("warmKiB", 256)
                .param("warmupSec", 20)
                .param("keySpace", 30000)
                .param("maxEntries", 8192)
                .param("valueKiB", 16)
                .profile(GrowthProfile.constant())
                .load(60.0, 4.0)
                .seed(2224L)
                .mechanism(Benign.WarmupThenStable::new)
                .mechanism(Benign.BoundedLruCache::new)
                .build();
    }
}
