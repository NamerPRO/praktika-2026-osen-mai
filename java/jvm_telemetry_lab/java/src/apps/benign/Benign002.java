package apps.benign;

import lab.appkit.App;
import lab.appkit.AppDefinition;
import lab.appkit.GrowthProfile;
import lab.appkit.mech.Benign;

/**
 * Стабильная работа с крупным рабочим набором на запрос (BENIGN_002)
 *
 * <p>Тип сценария: benign; класс: benign_stable.
 * Домен памяти: heap.
 * Механизм: короткоживущие объекты, постоянный рабочий набор.</p>
 *
 * <p>Ожидаемое поведение: память стабильна при большем объёме временных объектов</p>
 * <p>Ожидаемые телеметрические признаки: G1: нет устойчивого тренда</p>
 *
 * <p>Авторская разметка сгенерирована tools/gen_apps.py; логика сценария задаётся исключительно составом механизмов и параметрами.</p>
 */
public final class Benign002 {
    public static void main(String[] args) {
        App.run(define());
    }

    public static AppDefinition define() {
        return AppDefinition.of("BENIGN_002", "benign", "benign_stable")
                .description("Стабильная работа с крупным рабочим набором на запрос")
                .expected("память стабильна при большем объёме временных объектов")
                .expectedGrowthPattern("constant")
                .expectedMemoryDomain("heap")
                .expectedDetection("G1: нет устойчивого тренда")
                .retentionMechanism("короткоживущие объекты, постоянный рабочий набор")
                .classificationRationale("память стабильна: объекты умирают молодыми")
                .leakTypes("")
                .combination("single:StableWork")
                .param("workingKiB", 128)
                .profile(GrowthProfile.constant())
                .load(40.0, 4.0)
                .seed(1034L)
                .mechanism(Benign.StableWork::new)
                .build();
    }
}
