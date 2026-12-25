package apps.benign;

import lab.appkit.App;
import lab.appkit.AppDefinition;
import lab.appkit.GrowthProfile;
import lab.appkit.mech.Benign;

/**
 * Один переиспользуемый HttpClient (BENIGN_065)
 *
 * <p>Тип сценария: benign; класс: benign_pool_normal.
 * Домен памяти: threads.
 * Механизм: один переиспользуемый HttpClient.</p>
 *
 * <p>Ожидаемое поведение: число потоков и селекторов стабильно</p>
 * <p>Ожидаемые телеметрические признаки: threads стабильно</p>
 *
 * <p>Авторская разметка сгенерирована tools/gen_apps.py; логика сценария задаётся исключительно составом механизмов и параметрами.</p>
 */
public final class Benign065 {
    public static void main(String[] args) {
        App.run(define());
    }

    public static AppDefinition define() {
        return AppDefinition.of("BENIGN_065", "benign", "benign_pool_normal")
                .description("Один переиспользуемый HttpClient")
                .expected("число потоков и селекторов стабильно")
                .expectedGrowthPattern("constant")
                .expectedMemoryDomain("threads")
                .expectedDetection("threads стабильно")
                .retentionMechanism("один переиспользуемый HttpClient")
                .classificationRationale("число потоков и селекторов стабильно")
                .leakTypes("")
                .combination("single:ReusedHttpClient")
                .profile(GrowthProfile.constant())
                .load(80.0, 4.0)
                .seed(2105L)
                .mechanism(Benign.ReusedHttpClient::new)
                .build();
    }
}
