package apps.leak;

import lab.appkit.App;
import lab.appkit.AppDefinition;
import lab.appkit.GrowthProfile;
import lab.appkit.mech.Leaks;

/**
 * Executor Queue Growth: пул на запрос, задачи удерживаются в очереди (LEAK_079)
 *
 * <p>Тип сценария: leak; класс: resource_leak.
 * Домен памяти: heap, threads.
 * Механизм: пул создаётся на запрос, задачи удерживаются в очереди.</p>
 *
 * <p>Ожидаемое поведение: незакрытые executors и очереди накапливаются</p>
 * <p>Ожидаемые телеметрические признаки: G1: рост; container: threads</p>
 *
 * <p>Авторская разметка сгенерирована tools/gen_apps.py; логика сценария задаётся исключительно составом механизмов и параметрами.</p>
 */
public final class Leak079 {
    public static void main(String[] args) {
        App.run(define());
    }

    public static AppDefinition define() {
        return AppDefinition.of("LEAK_079", "leak", "resource_leak")
                .description("Executor Queue Growth: пул на запрос, задачи удерживаются в очереди")
                .expected("незакрытые executors и очереди накапливаются")
                .expectedGrowthPattern("linear")
                .expectedMemoryDomain("heap,threads")
                .expectedDetection("G1: рост; container: threads")
                .retentionMechanism("пул создаётся на запрос, задачи удерживаются в очереди")
                .classificationRationale("незакрытые executors и их очереди накапливаются")
                .leakTypes("Executor Queue Growth")
                .combination("single:ExecutorQueueGrowth")
                .param("payloadKiB", 64)
                .param("tasksPerRequest", 100)
                .profile(GrowthProfile.constant())
                .load(30.0, 4.0)
                .seed(1343L)
                .mechanism(Leaks.ExecutorQueueGrowth::new)
                .build();
    }
}
