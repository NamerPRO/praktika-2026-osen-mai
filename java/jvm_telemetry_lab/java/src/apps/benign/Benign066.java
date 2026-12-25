package apps.benign;

import lab.appkit.App;
import lab.appkit.AppDefinition;
import lab.appkit.GrowthProfile;
import lab.appkit.mech.Benign;

/**
 * Переиспользуемый клиент при росте нагрузки (BENIGN_066)
 *
 * <p>Тип сценария: benign; класс: benign_pool_normal.
 * Домен памяти: threads.
 * Механизм: один переиспользуемый HttpClient.</p>
 *
 * <p>Ожидаемое поведение: потоки стабильны при росте RPS</p>
 * <p>Ожидаемые телеметрические признаки: G1: наклон ~0</p>
 *
 * <p>Авторская разметка сгенерирована tools/gen_apps.py; логика сценария задаётся исключительно составом механизмов и параметрами.</p>
 */
public final class Benign066 {
    public static void main(String[] args) {
        App.run(define());
    }

    public static AppDefinition define() {
        return AppDefinition.of("BENIGN_066", "benign", "benign_pool_normal")
                .description("Переиспользуемый клиент при росте нагрузки")
                .expected("потоки стабильны при росте RPS")
                .expectedGrowthPattern("constant")
                .expectedMemoryDomain("threads")
                .expectedDetection("G1: наклон ~0")
                .retentionMechanism("один переиспользуемый HttpClient")
                .classificationRationale("число потоков и селекторов стабильно")
                .leakTypes("")
                .combination("single:ReusedHttpClient")
                .profile(GrowthProfile.linear(0.01))
                .load(60.0, 4.0)
                .seed(2122L)
                .mechanism(Benign.ReusedHttpClient::new)
                .build();
    }
}
