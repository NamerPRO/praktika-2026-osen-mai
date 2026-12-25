package apps.benign;

import lab.appkit.App;
import lab.appkit.AppDefinition;
import lab.appkit.GrowthProfile;
import lab.appkit.mech.Benign;

/**
 * Комбинация: пул соединений + переиспользуемый клиент (BENIGN_075)
 *
 * <p>Тип сценария: benign; класс: benign_pool_normal.
 * Домен памяти: native, threads.
 * Механизм: соединения берутся и возвращаются в пул + один переиспользуемый HttpClient.</p>
 *
 * <p>Ожидаемое поведение: ресурсы ограничены и переиспользуются</p>
 * <p>Ожидаемые телеметрические признаки: стабильно</p>
 *
 * <p>Авторская разметка сгенерирована tools/gen_apps.py; логика сценария задаётся исключительно составом механизмов и параметрами.</p>
 */
public final class Benign075 {
    public static void main(String[] args) {
        App.run(define());
    }

    public static AppDefinition define() {
        return AppDefinition.of("BENIGN_075", "benign", "benign_pool_normal")
                .description("Комбинация: пул соединений + переиспользуемый клиент")
                .expected("ресурсы ограничены и переиспользуются")
                .expectedGrowthPattern("constant")
                .expectedMemoryDomain("native,threads")
                .expectedDetection("стабильно")
                .retentionMechanism("соединения берутся и возвращаются в пул + один переиспользуемый HttpClient")
                .classificationRationale("размер пула фиксирован | число потоков и селекторов стабильно")
                .leakTypes("")
                .combination("ConnectionPoolNormal, ReusedHttpClient")
                .param("connBufferKiB", 64)
                .param("poolSize", 64)
                .profile(GrowthProfile.constant())
                .load(70.0, 8.0)
                .seed(2275L)
                .mechanism(Benign.ConnectionPoolNormal::new)
                .mechanism(Benign.ReusedHttpClient::new)
                .build();
    }
}
