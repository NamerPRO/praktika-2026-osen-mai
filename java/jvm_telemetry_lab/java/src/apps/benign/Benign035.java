package apps.benign;

import lab.appkit.App;
import lab.appkit.AppDefinition;
import lab.appkit.GrowthProfile;
import lab.appkit.mech.Benign;

/**
 * Отображаемые регионы освобождаются при перевыделении (BENIGN_035)
 *
 * <p>Тип сценария: benign; класс: benign_offheap_pool.
 * Домен памяти: offheap, native.
 * Механизм: отображаемые регионы освобождаются при перевыделении.</p>
 *
 * <p>Ожидаемое поведение: активен один регион за раз</p>
 * <p>Ожидаемые телеметрические признаки: mapped memory ограничена</p>
 *
 * <p>Авторская разметка сгенерирована tools/gen_apps.py; логика сценария задаётся исключительно составом механизмов и параметрами.</p>
 */
public final class Benign035 {
    public static void main(String[] args) {
        App.run(define());
    }

    public static AppDefinition define() {
        return AppDefinition.of("BENIGN_035", "benign", "benign_offheap_pool")
                .description("Отображаемые регионы освобождаются при перевыделении")
                .expected("активен один регион за раз")
                .expectedGrowthPattern("constant")
                .expectedMemoryDomain("offheap,native")
                .expectedDetection("mapped memory ограничена")
                .retentionMechanism("отображаемые регионы освобождаются при перевыделении")
                .classificationRationale("активен один регион за раз")
                .leakTypes("")
                .combination("single:MappedBufferReleased")
                .param("mapMiB", 8)
                .profile(GrowthProfile.constant())
                .load(40.0, 4.0)
                .seed(1595L)
                .mechanism(Benign.MappedBufferReleased::new)
                .build();
    }
}
