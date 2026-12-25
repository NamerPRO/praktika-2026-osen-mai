package apps.benign;

import lab.appkit.App;
import lab.appkit.AppDefinition;
import lab.appkit.GrowthProfile;
import lab.appkit.mech.Benign;

/**
 * ThreadLocal с очень крупным контекстом (BENIGN_051)
 *
 * <p>Тип сценария: benign; класс: benign_stable.
 * Домен памяти: heap.
 * Механизм: ThreadLocal очищается через remove() в finally.</p>
 *
 * <p>Ожидаемое поведение: высокий темп временных аллокаций без удержания</p>
 * <p>Ожидаемые телеметрические признаки: G1: наклон ~0</p>
 *
 * <p>Авторская разметка сгенерирована tools/gen_apps.py; логика сценария задаётся исключительно составом механизмов и параметрами.</p>
 */
public final class Benign051 {
    public static void main(String[] args) {
        App.run(define());
    }

    public static AppDefinition define() {
        return AppDefinition.of("BENIGN_051", "benign", "benign_stable")
                .description("ThreadLocal с очень крупным контекстом")
                .expected("высокий темп временных аллокаций без удержания")
                .expectedGrowthPattern("constant")
                .expectedMemoryDomain("heap")
                .expectedDetection("G1: наклон ~0")
                .retentionMechanism("ThreadLocal очищается через remove() в finally")
                .classificationRationale("контекст не остаётся на потоке")
                .leakTypes("")
                .combination("single:ThreadLocalRemoved")
                .param("contextKiB", 1024)
                .profile(GrowthProfile.constant())
                .load(40.0, 8.0)
                .seed(1867L)
                .mechanism(Benign.ThreadLocalRemoved::new)
                .build();
    }
}
