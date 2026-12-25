package apps.benign;

import lab.appkit.App;
import lab.appkit.AppDefinition;
import lab.appkit.GrowthProfile;
import lab.appkit.mech.Benign;

/**
 * ThreadLocal с крупным контекстом и очисткой (BENIGN_050)
 *
 * <p>Тип сценария: benign; класс: benign_stable.
 * Домен памяти: heap.
 * Механизм: ThreadLocal очищается через remove() в finally.</p>
 *
 * <p>Ожидаемое поведение: память освобождается каждый запрос</p>
 * <p>Ожидаемые телеметрические признаки: стабильно</p>
 *
 * <p>Авторская разметка сгенерирована tools/gen_apps.py; логика сценария задаётся исключительно составом механизмов и параметрами.</p>
 */
public final class Benign050 {
    public static void main(String[] args) {
        App.run(define());
    }

    public static AppDefinition define() {
        return AppDefinition.of("BENIGN_050", "benign", "benign_stable")
                .description("ThreadLocal с крупным контекстом и очисткой")
                .expected("память освобождается каждый запрос")
                .expectedGrowthPattern("constant")
                .expectedMemoryDomain("heap")
                .expectedDetection("стабильно")
                .retentionMechanism("ThreadLocal очищается через remove() в finally")
                .classificationRationale("контекст не остаётся на потоке")
                .leakTypes("")
                .combination("single:ThreadLocalRemoved")
                .param("contextKiB", 256)
                .profile(GrowthProfile.constant())
                .load(50.0, 8.0)
                .seed(1850L)
                .mechanism(Benign.ThreadLocalRemoved::new)
                .build();
    }
}
