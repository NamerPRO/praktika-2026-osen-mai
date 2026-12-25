package apps.benign;

import lab.appkit.App;
import lab.appkit.AppDefinition;
import lab.appkit.GrowthProfile;
import lab.appkit.mech.Benign;

/**
 * Большое скользящее окно (BENIGN_062)
 *
 * <p>Тип сценария: benign; класс: benign_streaming.
 * Домен памяти: heap.
 * Механизм: скользящее окно на ArrayDeque фиксированного размера.</p>
 *
 * <p>Ожидаемое поведение: заполнение окна и стабилизация</p>
 * <p>Ожидаемые телеметрические признаки: G1: ранний рост, затем плато</p>
 *
 * <p>Авторская разметка сгенерирована tools/gen_apps.py; логика сценария задаётся исключительно составом механизмов и параметрами.</p>
 */
public final class Benign062 {
    public static void main(String[] args) {
        App.run(define());
    }

    public static AppDefinition define() {
        return AppDefinition.of("BENIGN_062", "benign", "benign_streaming")
                .description("Большое скользящее окно")
                .expected("заполнение окна и стабилизация")
                .expectedGrowthPattern("fill_then_flat")
                .expectedMemoryDomain("heap")
                .expectedDetection("G1: ранний рост, затем плато")
                .retentionMechanism("скользящее окно на ArrayDeque фиксированного размера")
                .classificationRationale("окно ограничено, старое вытесняется")
                .leakTypes("")
                .combination("single:SlidingWindowDeque")
                .param("eventKiB", 8)
                .param("maxWindow", 256)
                .profile(GrowthProfile.constant())
                .load(60.0, 4.0)
                .seed(2054L)
                .mechanism(Benign.SlidingWindowDeque::new)
                .build();
    }
}
