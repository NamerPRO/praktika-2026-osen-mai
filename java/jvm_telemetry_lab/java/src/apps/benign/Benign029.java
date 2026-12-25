package apps.benign;

import lab.appkit.App;
import lab.appkit.AppDefinition;
import lab.appkit.GrowthProfile;
import lab.appkit.mech.Benign;

/**
 * Большой пул соединений (BENIGN_029)
 *
 * <p>Тип сценария: benign; класс: benign_pool_normal.
 * Домен памяти: native.
 * Механизм: соединения берутся и возвращаются в пул.</p>
 *
 * <p>Ожидаемое поведение: стабильный объём буферов пула</p>
 * <p>Ожидаемые телеметрические признаки: стабильно</p>
 *
 * <p>Авторская разметка сгенерирована tools/gen_apps.py; логика сценария задаётся исключительно составом механизмов и параметрами.</p>
 */
public final class Benign029 {
    public static void main(String[] args) {
        App.run(define());
    }

    public static AppDefinition define() {
        return AppDefinition.of("BENIGN_029", "benign", "benign_pool_normal")
                .description("Большой пул соединений")
                .expected("стабильный объём буферов пула")
                .expectedGrowthPattern("constant")
                .expectedMemoryDomain("native")
                .expectedDetection("стабильно")
                .retentionMechanism("соединения берутся и возвращаются в пул")
                .classificationRationale("размер пула фиксирован")
                .leakTypes("")
                .combination("single:ConnectionPoolNormal")
                .param("connBufferKiB", 32)
                .param("poolSize", 256)
                .profile(GrowthProfile.constant())
                .load(60.0, 8.0)
                .seed(1493L)
                .mechanism(Benign.ConnectionPoolNormal::new)
                .build();
    }
}
