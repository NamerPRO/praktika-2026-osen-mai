package apps.benign;

import lab.appkit.App;
import lab.appkit.AppDefinition;
import lab.appkit.GrowthProfile;
import lab.appkit.mech.Benign;

/**
 * Скользящее окно фиксированного размера (BENIGN_061)
 *
 * <p>Тип сценария: benign; класс: benign_streaming.
 * Домен памяти: heap.
 * Механизм: скользящее окно на ArrayDeque фиксированного размера.</p>
 *
 * <p>Ожидаемое поведение: окно ограничено, старое вытесняется</p>
 * <p>Ожидаемые телеметрические признаки: G1: стабильно</p>
 *
 * <p>Авторская разметка сгенерирована tools/gen_apps.py; логика сценария задаётся исключительно составом механизмов и параметрами.</p>
 */
public final class Benign061 {
    public static void main(String[] args) {
        App.run(define());
    }

    public static AppDefinition define() {
        return AppDefinition.of("BENIGN_061", "benign", "benign_streaming")
                .description("Скользящее окно фиксированного размера")
                .expected("окно ограничено, старое вытесняется")
                .expectedGrowthPattern("constant")
                .expectedMemoryDomain("heap")
                .expectedDetection("G1: стабильно")
                .retentionMechanism("скользящее окно на ArrayDeque фиксированного размера")
                .classificationRationale("окно ограничено, старое вытесняется")
                .leakTypes("")
                .combination("single:SlidingWindowDeque")
                .param("eventKiB", 4)
                .param("maxWindow", 64)
                .profile(GrowthProfile.constant())
                .load(80.0, 4.0)
                .seed(2037L)
                .mechanism(Benign.SlidingWindowDeque::new)
                .build();
    }
}
