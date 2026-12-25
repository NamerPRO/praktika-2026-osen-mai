package apps.leak;

import lab.appkit.App;
import lab.appkit.AppDefinition;
import lab.appkit.GrowthProfile;
import lab.appkit.mech.Leaks;

/**
 * Deadlock: циклическое ожидание двух мониторов (LEAK_025)
 *
 * <p>Тип сценария: resource_exhaustion; класс: resource_exhaustion.
 * Домен памяти: threads.
 * Механизм: циклическое ожидание через вложенные synchronized.</p>
 *
 * <p>Ожидаемое поведение: память стабильна, истощаются потоки; не утечка памяти</p>
 * <p>Ожидаемые телеметрические признаки: классификация resource_exhaustion; G1 не должен давать leak</p>
 *
 * <p>Авторская разметка сгенерирована tools/gen_apps.py; логика сценария задаётся исключительно составом механизмов и параметрами.</p>
 */
public final class Leak025 {
    public static void main(String[] args) {
        App.run(define());
    }

    public static AppDefinition define() {
        return AppDefinition.of("LEAK_025", "resource_exhaustion", "resource_exhaustion")
                .description("Deadlock: циклическое ожидание двух мониторов")
                .expected("память стабильна, истощаются потоки; не утечка памяти")
                .expectedGrowthPattern("step")
                .expectedMemoryDomain("threads")
                .expectedDetection("классификация resource_exhaustion; G1 не должен давать leak")
                .retentionMechanism("циклическое ожидание через вложенные synchronized")
                .classificationRationale("формально не утечка памяти, а истощение потоков")
                .leakTypes("Deadlock")
                .combination("single:Deadlock")
                .param("heldMiB", 8)
                .profile(GrowthProfile.constant())
                .load(20.0, 4.0)
                .seed(425L)
                .mechanism(Leaks.Deadlock::new)
                .build();
    }
}
