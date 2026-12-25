package apps.benign;

import lab.appkit.App;
import lab.appkit.AppDefinition;
import lab.appkit.GrowthProfile;
import lab.appkit.mech.Benign;

/**
 * Комбинация: прогрев + изменение нагрузки (BENIGN_085)
 *
 * <p>Тип сценария: benign; класс: benign_warmup.
 * Домен памяти: heap.
 * Механизм: интенсивный прогрев с последующей стабилизацией + память не зависит от интенсивности запросов.</p>
 *
 * <p>Ожидаемое поведение: прогрев, затем стабильность при меняющейся нагрузке</p>
 * <p>Ожидаемые телеметрические признаки: G1: наклон после Tw ~0</p>
 *
 * <p>Авторская разметка сгенерирована tools/gen_apps.py; логика сценария задаётся исключительно составом механизмов и параметрами.</p>
 */
public final class Benign085 {
    public static void main(String[] args) {
        App.run(define());
    }

    public static AppDefinition define() {
        return AppDefinition.of("BENIGN_085", "benign", "benign_warmup")
                .description("Комбинация: прогрев + изменение нагрузки")
                .expected("прогрев, затем стабильность при меняющейся нагрузке")
                .expectedGrowthPattern("warmup_then_flat")
                .expectedMemoryDomain("heap")
                .expectedDetection("G1: наклон после Tw ~0")
                .retentionMechanism("интенсивный прогрев с последующей стабилизацией + память не зависит от интенсивности запросов")
                .classificationRationale("рост только в прогрев, затем плато | аллокация и освобождение, память стабильна")
                .leakTypes("")
                .combination("WarmupThenStable, LoadChangeNoLeak")
                .param("stableKiB", 4)
                .param("warmKiB", 512)
                .param("warmupSec", 30)
                .param("perRequestKiB", 16)
                .profile(GrowthProfile.step(0.5, 90))
                .load(60.0, 4.0)
                .seed(2445L)
                .mechanism(Benign.WarmupThenStable::new)
                .mechanism(Benign.LoadChangeNoLeak::new)
                .build();
    }
}
