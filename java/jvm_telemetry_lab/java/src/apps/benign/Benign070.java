package apps.benign;

import lab.appkit.App;
import lab.appkit.AppDefinition;
import lab.appkit.GrowthProfile;
import lab.appkit.mech.Benign;

/**
 * Чтение/запись файла с корректным закрытием (BENIGN_070)
 *
 * <p>Тип сценария: benign; класс: benign_pool_normal.
 * Домен памяти: native.
 * Механизм: файловые каналы закрываются через try-with-resources.</p>
 *
 * <p>Ожидаемое поведение: дескрипторы не накапливаются</p>
 * <p>Ожидаемые телеметрические признаки: container: стабильно</p>
 *
 * <p>Авторская разметка сгенерирована tools/gen_apps.py; логика сценария задаётся исключительно составом механизмов и параметрами.</p>
 */
public final class Benign070 {
    public static void main(String[] args) {
        App.run(define());
    }

    public static AppDefinition define() {
        return AppDefinition.of("BENIGN_070", "benign", "benign_pool_normal")
                .description("Чтение/запись файла с корректным закрытием")
                .expected("дескрипторы не накапливаются")
                .expectedGrowthPattern("constant")
                .expectedMemoryDomain("native")
                .expectedDetection("container: стабильно")
                .retentionMechanism("файловые каналы закрываются через try-with-resources")
                .classificationRationale("дескрипторы не накапливаются")
                .leakTypes("")
                .combination("single:FileRoundTrip")
                .param("chunkKiB", 16)
                .profile(GrowthProfile.constant())
                .load(60.0, 4.0)
                .seed(2190L)
                .mechanism(Benign.FileRoundTrip::new)
                .build();
    }
}
