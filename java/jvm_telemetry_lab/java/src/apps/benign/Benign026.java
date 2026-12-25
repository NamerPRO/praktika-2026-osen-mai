package apps.benign;

import lab.appkit.App;
import lab.appkit.AppDefinition;
import lab.appkit.GrowthProfile;
import lab.appkit.mech.Benign;

/**
 * Большой пул потоков, нормальная работа (BENIGN_026)
 *
 * <p>Тип сценария: benign; класс: benign_pool_normal.
 * Домен памяти: threads.
 * Механизм: один управляемый пул, корректное завершение.</p>
 *
 * <p>Ожидаемое поведение: потоки ограничены размером пула</p>
 * <p>Ожидаемые телеметрические признаки: threads стабильно</p>
 *
 * <p>Авторская разметка сгенерирована tools/gen_apps.py; логика сценария задаётся исключительно составом механизмов и параметрами.</p>
 */
public final class Benign026 {
    public static void main(String[] args) {
        App.run(define());
    }

    public static AppDefinition define() {
        return AppDefinition.of("BENIGN_026", "benign", "benign_pool_normal")
                .description("Большой пул потоков, нормальная работа")
                .expected("потоки ограничены размером пула")
                .expectedGrowthPattern("constant")
                .expectedMemoryDomain("threads")
                .expectedDetection("threads стабильно")
                .retentionMechanism("один управляемый пул, корректное завершение")
                .classificationRationale("число потоков ограничено")
                .leakTypes("")
                .combination("single:ThreadPoolNormal")
                .param("poolSize", 16)
                .param("taskKiB", 64)
                .profile(GrowthProfile.constant())
                .load(50.0, 8.0)
                .seed(1442L)
                .mechanism(Benign.ThreadPoolNormal::new)
                .build();
    }
}
