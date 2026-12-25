package apps.benign;

import lab.appkit.App;
import lab.appkit.AppDefinition;
import lab.appkit.GrowthProfile;
import lab.appkit.mech.Benign;

/**
 * Нормальный пул потоков с корректным завершением (BENIGN_025)
 *
 * <p>Тип сценария: benign; класс: benign_pool_normal.
 * Домен памяти: threads.
 * Механизм: один управляемый пул, корректное завершение.</p>
 *
 * <p>Ожидаемое поведение: число потоков ограничено</p>
 * <p>Ожидаемые телеметрические признаки: container: threads стабильно</p>
 *
 * <p>Авторская разметка сгенерирована tools/gen_apps.py; логика сценария задаётся исключительно составом механизмов и параметрами.</p>
 */
public final class Benign025 {
    public static void main(String[] args) {
        App.run(define());
    }

    public static AppDefinition define() {
        return AppDefinition.of("BENIGN_025", "benign", "benign_pool_normal")
                .description("Нормальный пул потоков с корректным завершением")
                .expected("число потоков ограничено")
                .expectedGrowthPattern("constant")
                .expectedMemoryDomain("threads")
                .expectedDetection("container: threads стабильно")
                .retentionMechanism("один управляемый пул, корректное завершение")
                .classificationRationale("число потоков ограничено")
                .leakTypes("")
                .combination("single:ThreadPoolNormal")
                .param("poolSize", 4)
                .param("taskKiB", 16)
                .profile(GrowthProfile.constant())
                .load(60.0, 4.0)
                .seed(1425L)
                .mechanism(Benign.ThreadPoolNormal::new)
                .build();
    }
}
