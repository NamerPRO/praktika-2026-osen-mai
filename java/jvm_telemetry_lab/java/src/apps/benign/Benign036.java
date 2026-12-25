package apps.benign;

import lab.appkit.App;
import lab.appkit.AppDefinition;
import lab.appkit.GrowthProfile;
import lab.appkit.mech.Benign;

/**
 * Крупные переиспользуемые отображаемые регионы (BENIGN_036)
 *
 * <p>Тип сценария: benign; класс: benign_offheap_pool.
 * Домен памяти: offheap, native.
 * Механизм: отображаемые регионы освобождаются при перевыделении.</p>
 *
 * <p>Ожидаемое поведение: объём mapped постоянен</p>
 * <p>Ожидаемые телеметрические признаки: стабильно</p>
 *
 * <p>Авторская разметка сгенерирована tools/gen_apps.py; логика сценария задаётся исключительно составом механизмов и параметрами.</p>
 */
public final class Benign036 {
    public static void main(String[] args) {
        App.run(define());
    }

    public static AppDefinition define() {
        return AppDefinition.of("BENIGN_036", "benign", "benign_offheap_pool")
                .description("Крупные переиспользуемые отображаемые регионы")
                .expected("объём mapped постоянен")
                .expectedGrowthPattern("constant")
                .expectedMemoryDomain("offheap,native")
                .expectedDetection("стабильно")
                .retentionMechanism("отображаемые регионы освобождаются при перевыделении")
                .classificationRationale("активен один регион за раз")
                .leakTypes("")
                .combination("single:MappedBufferReleased")
                .param("mapMiB", 32)
                .profile(GrowthProfile.constant())
                .load(30.0, 4.0)
                .seed(1612L)
                .mechanism(Benign.MappedBufferReleased::new)
                .build();
    }
}
