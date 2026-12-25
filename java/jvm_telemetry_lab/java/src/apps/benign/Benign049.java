package apps.benign;

import lab.appkit.App;
import lab.appkit.AppDefinition;
import lab.appkit.GrowthProfile;
import lab.appkit.mech.Benign;

/**
 * ThreadLocal очищается через remove() (BENIGN_049)
 *
 * <p>Тип сценария: benign; класс: benign_stable.
 * Домен памяти: heap.
 * Механизм: ThreadLocal очищается через remove() в finally.</p>
 *
 * <p>Ожидаемое поведение: контекст не остаётся на потоке</p>
 * <p>Ожидаемые телеметрические признаки: G1: стабильно</p>
 *
 * <p>Авторская разметка сгенерирована tools/gen_apps.py; логика сценария задаётся исключительно составом механизмов и параметрами.</p>
 */
public final class Benign049 {
    public static void main(String[] args) {
        App.run(define());
    }

    public static AppDefinition define() {
        return AppDefinition.of("BENIGN_049", "benign", "benign_stable")
                .description("ThreadLocal очищается через remove()")
                .expected("контекст не остаётся на потоке")
                .expectedGrowthPattern("constant")
                .expectedMemoryDomain("heap")
                .expectedDetection("G1: стабильно")
                .retentionMechanism("ThreadLocal очищается через remove() в finally")
                .classificationRationale("контекст не остаётся на потоке")
                .leakTypes("")
                .combination("single:ThreadLocalRemoved")
                .param("contextKiB", 64)
                .profile(GrowthProfile.constant())
                .load(60.0, 8.0)
                .seed(1833L)
                .mechanism(Benign.ThreadLocalRemoved::new)
                .build();
    }
}
