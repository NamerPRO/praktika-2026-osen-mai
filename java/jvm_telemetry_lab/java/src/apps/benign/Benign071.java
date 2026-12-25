package apps.benign;

import lab.appkit.App;
import lab.appkit.AppDefinition;
import lab.appkit.GrowthProfile;
import lab.appkit.mech.Benign;

/**
 * Файловые операции с крупными чанками (BENIGN_071)
 *
 * <p>Тип сценария: benign; класс: benign_pool_normal.
 * Домен памяти: native.
 * Механизм: файловые каналы закрываются через try-with-resources.</p>
 *
 * <p>Ожидаемое поведение: стабильный объём буферов</p>
 * <p>Ожидаемые телеметрические признаки: стабильно</p>
 *
 * <p>Авторская разметка сгенерирована tools/gen_apps.py; логика сценария задаётся исключительно составом механизмов и параметрами.</p>
 */
public final class Benign071 {
    public static void main(String[] args) {
        App.run(define());
    }

    public static AppDefinition define() {
        return AppDefinition.of("BENIGN_071", "benign", "benign_pool_normal")
                .description("Файловые операции с крупными чанками")
                .expected("стабильный объём буферов")
                .expectedGrowthPattern("constant")
                .expectedMemoryDomain("native")
                .expectedDetection("стабильно")
                .retentionMechanism("файловые каналы закрываются через try-with-resources")
                .classificationRationale("дескрипторы не накапливаются")
                .leakTypes("")
                .combination("single:FileRoundTrip")
                .param("chunkKiB", 256)
                .profile(GrowthProfile.constant())
                .load(40.0, 4.0)
                .seed(2207L)
                .mechanism(Benign.FileRoundTrip::new)
                .build();
    }
}
