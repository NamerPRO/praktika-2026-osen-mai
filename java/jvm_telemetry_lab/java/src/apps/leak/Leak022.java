package apps.leak;

import lab.appkit.App;
import lab.appkit.AppDefinition;
import lab.appkit.GrowthProfile;
import lab.appkit.mech.Leaks;

/**
 * Thread Leak с большим числом потоков на запрос (LEAK_022)
 *
 * <p>Тип сценария: leak; класс: thread_leak.
 * Домен памяти: threads.
 * Механизм: пул потоков создаётся на запрос и не закрывается.</p>
 *
 * <p>Ожидаемое поведение: быстрый рост числа потоков, риск исчерпания потоков хоста</p>
 * <p>Ожидаемые телеметрические признаки: container telemetry: резкий рост threads и native memory</p>
 *
 * <p>Авторская разметка сгенерирована tools/gen_apps.py; логика сценария задаётся исключительно составом механизмов и параметрами.</p>
 */
public final class Leak022 {
    public static void main(String[] args) {
        App.run(define());
    }

    public static AppDefinition define() {
        return AppDefinition.of("LEAK_022", "leak", "thread_leak")
                .description("Thread Leak с большим числом потоков на запрос")
                .expected("быстрый рост числа потоков, риск исчерпания потоков хоста")
                .expectedGrowthPattern("linear")
                .expectedMemoryDomain("threads")
                .expectedDetection("container telemetry: резкий рост threads и native memory")
                .retentionMechanism("пул потоков создаётся на запрос и не закрывается")
                .classificationRationale("рабочие потоки — GC roots, накапливаются без shutdown()")
                .leakTypes("Thread Leak")
                .combination("single:ThreadLeak")
                .param("threadsPerRequest", 8)
                .profile(GrowthProfile.constant())
                .load(10.0, 4.0)
                .seed(374L)
                .mechanism(Leaks.ThreadLeak::new)
                .build();
    }
}
