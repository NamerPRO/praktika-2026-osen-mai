package apps.benign;

import lab.appkit.App;
import lab.appkit.AppDefinition;
import lab.appkit.GrowthProfile;
import lab.appkit.mech.Benign;

/**
 * Метрики с ограниченным набором значений тегов (BENIGN_044)
 *
 * <p>Тип сценария: benign; класс: benign_stable.
 * Домен памяти: heap.
 * Механизм: метрики с ограниченным набором значений тегов.</p>
 *
 * <p>Ожидаемое поведение: кардинальность ограничена четырьмя сериями</p>
 * <p>Ожидаемые телеметрические признаки: стабильно</p>
 *
 * <p>Авторская разметка сгенерирована tools/gen_apps.py; логика сценария задаётся исключительно составом механизмов и параметрами.</p>
 */
public final class Benign044 {
    public static void main(String[] args) {
        App.run(define());
    }

    public static AppDefinition define() {
        return AppDefinition.of("BENIGN_044", "benign", "benign_stable")
                .description("Метрики с ограниченным набором значений тегов")
                .expected("кардинальность ограничена четырьмя сериями")
                .expectedGrowthPattern("constant")
                .expectedMemoryDomain("heap")
                .expectedDetection("стабильно")
                .retentionMechanism("метрики с ограниченным набором значений тегов")
                .classificationRationale("кардинальность ограничена")
                .leakTypes("")
                .combination("single:MetricsBoundedTags")
                .profile(GrowthProfile.constant())
                .load(80.0, 4.0)
                .seed(1748L)
                .mechanism(Benign.MetricsBoundedTags::new)
                .build();
    }
}
