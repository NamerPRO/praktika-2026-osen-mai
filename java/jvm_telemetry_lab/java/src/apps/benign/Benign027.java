package apps.benign;

import lab.appkit.App;
import lab.appkit.AppDefinition;
import lab.appkit.GrowthProfile;
import lab.appkit.mech.Benign;

/**
 * Нормальный пул соединений (BENIGN_027)
 *
 * <p>Тип сценария: benign; класс: benign_pool_normal.
 * Домен памяти: native.
 * Механизм: соединения берутся и возвращаются в пул.</p>
 *
 * <p>Ожидаемое поведение: размер пула фиксирован, соединения возвращаются</p>
 * <p>Ожидаемые телеметрические признаки: container: стабильно</p>
 *
 * <p>Авторская разметка сгенерирована tools/gen_apps.py; логика сценария задаётся исключительно составом механизмов и параметрами.</p>
 */
public final class Benign027 {
    public static void main(String[] args) {
        App.run(define());
    }

    public static AppDefinition define() {
        return AppDefinition.of("BENIGN_027", "benign", "benign_pool_normal")
                .description("Нормальный пул соединений")
                .expected("размер пула фиксирован, соединения возвращаются")
                .expectedGrowthPattern("constant")
                .expectedMemoryDomain("native")
                .expectedDetection("container: стабильно")
                .retentionMechanism("соединения берутся и возвращаются в пул")
                .classificationRationale("размер пула фиксирован")
                .leakTypes("")
                .combination("single:ConnectionPoolNormal")
                .param("connBufferKiB", 64)
                .param("poolSize", 64)
                .profile(GrowthProfile.constant())
                .load(60.0, 8.0)
                .seed(1459L)
                .mechanism(Benign.ConnectionPoolNormal::new)
                .build();
    }
}
