package apps.leak;

import lab.appkit.App;
import lab.appkit.AppDefinition;
import lab.appkit.GrowthProfile;
import lab.appkit.mech.Leaks;

/**
 * Metaspace Class Growth: retained Class-объекты (LEAK_042)
 *
 * <p>Тип сценария: leak; класс: metaspace_growth.
 * Домен памяти: metaspace.
 * Механизм: retained Class-объекты удерживают Metaspace.</p>
 *
 * <p>Ожидаемое поведение: Metaspace растёт без выгрузки классов</p>
 * <p>Ожидаемые телеметрические признаки: H_meta: рост; G1 может быть нейтрален</p>
 *
 * <p>Авторская разметка сгенерирована tools/gen_apps.py; логика сценария задаётся исключительно составом механизмов и параметрами.</p>
 */
public final class Leak042 {
    public static void main(String[] args) {
        App.run(define());
    }

    public static AppDefinition define() {
        return AppDefinition.of("LEAK_042", "leak", "metaspace_growth")
                .description("Metaspace Class Growth: retained Class-объекты")
                .expected("Metaspace растёт без выгрузки классов")
                .expectedGrowthPattern("linear")
                .expectedMemoryDomain("metaspace")
                .expectedDetection("H_meta: рост; G1 может быть нейтрален")
                .retentionMechanism("retained Class-объекты удерживают Metaspace")
                .classificationRationale("классы не выгружаются, Metaspace растёт")
                .leakTypes("Metaspace Growth")
                .combination("single:MetaspaceClassGrowth")
                .param("classesPerStep", 5)
                .profile(GrowthProfile.constant())
                .load(4.0, 2.0)
                .seed(714L)
                .mechanism(Leaks.MetaspaceClassGrowth::new)
                .build();
    }
}
