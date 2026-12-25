package apps.leak;

import lab.appkit.App;
import lab.appkit.AppDefinition;
import lab.appkit.GrowthProfile;
import lab.appkit.mech.Leaks;

/**
 * Executor Queue Growth с крупными очередями (LEAK_080)
 *
 * <p>Тип сценария: leak; класс: resource_leak.
 * Домен памяти: heap, threads.
 * Механизм: пул создаётся на запрос, задачи удерживаются в очереди.</p>
 *
 * <p>Ожидаемое поведение: быстрое накопление задач и потоков</p>
 * <p>Ожидаемые телеметрические признаки: resource-контекст: рост heap и threads</p>
 *
 * <p>Авторская разметка сгенерирована tools/gen_apps.py; логика сценария задаётся исключительно составом механизмов и параметрами.</p>
 */
public final class Leak080 {
    public static void main(String[] args) {
        App.run(define());
    }

    public static AppDefinition define() {
        return AppDefinition.of("LEAK_080", "leak", "resource_leak")
                .description("Executor Queue Growth с крупными очередями")
                .expected("быстрое накопление задач и потоков")
                .expectedGrowthPattern("linear")
                .expectedMemoryDomain("heap,threads")
                .expectedDetection("resource-контекст: рост heap и threads")
                .retentionMechanism("пул создаётся на запрос, задачи удерживаются в очереди")
                .classificationRationale("незакрытые executors и их очереди накапливаются")
                .leakTypes("Executor Queue Growth")
                .combination("single:ExecutorQueueGrowth")
                .param("payloadKiB", 32)
                .param("tasksPerRequest", 500)
                .profile(GrowthProfile.constant())
                .load(20.0, 4.0)
                .seed(1360L)
                .mechanism(Leaks.ExecutorQueueGrowth::new)
                .build();
    }
}
