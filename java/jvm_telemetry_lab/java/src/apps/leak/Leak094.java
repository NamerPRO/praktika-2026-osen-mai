package apps.leak;

import lab.appkit.App;
import lab.appkit.AppDefinition;
import lab.appkit.GrowthProfile;
import lab.appkit.mech.Leaks;

/**
 * Комбинация: утечка потоков + накопление задач в очередях (LEAK_094)
 *
 * <p>Тип сценария: leak; класс: thread_leak.
 * Домен памяти: threads, heap.
 * Механизм: пул потоков создаётся на запрос и не закрывается + пул создаётся на запрос, задачи удерживаются в очереди.</p>
 *
 * <p>Ожидаемое поведение: растут потоки и удерживаемые задачи</p>
 * <p>Ожидаемые телеметрические признаки: container: threads и heap растут одновременно</p>
 *
 * <p>Авторская разметка сгенерирована tools/gen_apps.py; логика сценария задаётся исключительно составом механизмов и параметрами.</p>
 */
public final class Leak094 {
    public static void main(String[] args) {
        App.run(define());
    }

    public static AppDefinition define() {
        return AppDefinition.of("LEAK_094", "leak", "thread_leak")
                .description("Комбинация: утечка потоков + накопление задач в очередях")
                .expected("растут потоки и удерживаемые задачи")
                .expectedGrowthPattern("linear")
                .expectedMemoryDomain("threads,heap")
                .expectedDetection("container: threads и heap растут одновременно")
                .retentionMechanism("пул потоков создаётся на запрос и не закрывается + пул создаётся на запрос, задачи удерживаются в очереди")
                .classificationRationale("рабочие потоки — GC roots, накапливаются без shutdown() | незакрытые executors и их очереди накапливаются")
                .leakTypes("Thread Leak,Executor Queue Growth")
                .combination("ThreadLeak, ExecutorQueueGrowth")
                .param("threadsPerRequest", 2)
                .param("payloadKiB", 64)
                .param("tasksPerRequest", 50)
                .profile(GrowthProfile.constant())
                .load(20.0, 4.0)
                .seed(1598L)
                .mechanism(Leaks.ThreadLeak::new)
                .mechanism(Leaks.ExecutorQueueGrowth::new)
                .build();
    }
}
