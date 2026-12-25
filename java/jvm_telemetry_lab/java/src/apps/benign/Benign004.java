package apps.benign;

import lab.appkit.App;
import lab.appkit.AppDefinition;
import lab.appkit.GrowthProfile;
import lab.appkit.mech.Benign;

/**
 * Прогрев 45 с с интенсивной JIT-компиляцией (BENIGN_004)
 *
 * <p>Тип сценария: benign; класс: benign_warmup.
 * Домен памяти: heap.
 * Механизм: интенсивный прогрев с последующей стабилизацией.</p>
 *
 * <p>Ожидаемое поведение: длинный прогрев, затем ровное плато</p>
 * <p>Ожидаемые телеметрические признаки: Warmup: Tw ≈ 45 с; G1 после Tw нейтрален</p>
 *
 * <p>Авторская разметка сгенерирована tools/gen_apps.py; логика сценария задаётся исключительно составом механизмов и параметрами.</p>
 */
public final class Benign004 {
    public static void main(String[] args) {
        App.run(define());
    }

    public static AppDefinition define() {
        return AppDefinition.of("BENIGN_004", "benign", "benign_warmup")
                .description("Прогрев 45 с с интенсивной JIT-компиляцией")
                .expected("длинный прогрев, затем ровное плато")
                .expectedGrowthPattern("warmup_then_flat")
                .expectedMemoryDomain("heap")
                .expectedDetection("Warmup: Tw ≈ 45 с; G1 после Tw нейтрален")
                .retentionMechanism("интенсивный прогрев с последующей стабилизацией")
                .classificationRationale("рост только в прогрев, затем плато")
                .leakTypes("")
                .combination("single:WarmupThenStable")
                .param("stableKiB", 8)
                .param("warmKiB", 1024)
                .param("warmupSec", 45)
                .profile(GrowthProfile.constant())
                .load(50.0, 4.0)
                .seed(1068L)
                .mechanism(Benign.WarmupThenStable::new)
                .build();
    }
}
