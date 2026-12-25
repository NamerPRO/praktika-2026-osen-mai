package apps.benign;

import lab.appkit.App;
import lab.appkit.AppDefinition;
import lab.appkit.GrowthProfile;
import lab.appkit.mech.Benign;

/**
 * Малый пул соединений с крупными буферами (BENIGN_028)
 *
 * <p>Тип сценария: benign; класс: benign_pool_normal.
 * Домен памяти: native.
 * Механизм: соединения берутся и возвращаются в пул.</p>
 *
 * <p>Ожидаемое поведение: корректный отказ при исчерпании пула без утечки</p>
 * <p>Ожидаемые телеметрические признаки: G1: стабильный уровень</p>
 *
 * <p>Авторская разметка сгенерирована tools/gen_apps.py; логика сценария задаётся исключительно составом механизмов и параметрами.</p>
 */
public final class Benign028 {
    public static void main(String[] args) {
        App.run(define());
    }

    public static AppDefinition define() {
        return AppDefinition.of("BENIGN_028", "benign", "benign_pool_normal")
                .description("Малый пул соединений с крупными буферами")
                .expected("корректный отказ при исчерпании пула без утечки")
                .expectedGrowthPattern("constant")
                .expectedMemoryDomain("native")
                .expectedDetection("G1: стабильный уровень")
                .retentionMechanism("соединения берутся и возвращаются в пул")
                .classificationRationale("размер пула фиксирован")
                .leakTypes("")
                .combination("single:ConnectionPoolNormal")
                .param("connBufferKiB", 128)
                .param("poolSize", 32)
                .profile(GrowthProfile.constant())
                .load(80.0, 8.0)
                .seed(1476L)
                .mechanism(Benign.ConnectionPoolNormal::new)
                .build();
    }
}
