package apps.benign;

import lab.appkit.App;
import lab.appkit.AppDefinition;
import lab.appkit.GrowthProfile;
import lab.appkit.mech.Benign;

/**
 * Стабильная работа: короткоживущие объекты, постоянный рабочий набор (BENIGN_001)
 *
 * <p>Тип сценария: benign; класс: benign_stable.
 * Домен памяти: heap.
 * Механизм: короткоживущие объекты, постоянный рабочий набор.</p>
 *
 * <p>Ожидаемое поведение: heap стабилен, объекты умирают молодыми</p>
 * <p>Ожидаемые телеметрические признаки: ожидается CLEAN_CASE; G1 наклон ~0</p>
 *
 * <p>Авторская разметка сгенерирована tools/gen_apps.py; логика сценария задаётся исключительно составом механизмов и параметрами.</p>
 */
public final class Benign001 {
    public static void main(String[] args) {
        App.run(define());
    }

    public static AppDefinition define() {
        return AppDefinition.of("BENIGN_001", "benign", "benign_stable")
                .description("Стабильная работа: короткоживущие объекты, постоянный рабочий набор")
                .expected("heap стабилен, объекты умирают молодыми")
                .expectedGrowthPattern("constant")
                .expectedMemoryDomain("heap")
                .expectedDetection("ожидается CLEAN_CASE; G1 наклон ~0")
                .retentionMechanism("короткоживущие объекты, постоянный рабочий набор")
                .classificationRationale("память стабильна: объекты умирают молодыми")
                .leakTypes("")
                .combination("single:StableWork")
                .param("workingKiB", 16)
                .profile(GrowthProfile.constant())
                .load(60.0, 4.0)
                .seed(1017L)
                .mechanism(Benign.StableWork::new)
                .build();
    }
}
