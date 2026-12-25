package apps.leak;

import lab.appkit.App;
import lab.appkit.AppDefinition;
import lab.appkit.GrowthProfile;
import lab.appkit.mech.Leaks;

/**
 * Deadlock Pro: вложенные compute двух карт (LEAK_026)
 *
 * <p>Тип сценария: resource_exhaustion; класс: resource_exhaustion.
 * Домен памяти: threads.
 * Механизм: вложенные compute двух карт — скрытый deadlock.</p>
 *
 * <p>Ожидаемое поведение: потоки залипают, память стабильна</p>
 * <p>Ожидаемые телеметрические признаки: resource_exhaustion, без ложного heap-вердикта</p>
 *
 * <p>Авторская разметка сгенерирована tools/gen_apps.py; логика сценария задаётся исключительно составом механизмов и параметрами.</p>
 */
public final class Leak026 {
    public static void main(String[] args) {
        App.run(define());
    }

    public static AppDefinition define() {
        return AppDefinition.of("LEAK_026", "resource_exhaustion", "resource_exhaustion")
                .description("Deadlock Pro: вложенные compute двух карт")
                .expected("потоки залипают, память стабильна")
                .expectedGrowthPattern("step")
                .expectedMemoryDomain("threads")
                .expectedDetection("resource_exhaustion, без ложного heap-вердикта")
                .retentionMechanism("вложенные compute двух карт — скрытый deadlock")
                .classificationRationale("циклический захват блокировок внутри библиотечного метода")
                .leakTypes("Deadlock Pro")
                .combination("single:ConcurrentHashMapComputeDeadlock")
                .profile(GrowthProfile.constant())
                .load(20.0, 4.0)
                .seed(442L)
                .mechanism(Leaks.ConcurrentHashMapComputeDeadlock::new)
                .build();
    }
}
