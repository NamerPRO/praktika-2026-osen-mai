package apps.leak;

import lab.appkit.App;
import lab.appkit.AppDefinition;
import lab.appkit.GrowthProfile;
import lab.appkit.mech.Leaks;

/**
 * Thread Leak: пул потоков на запрос без shutdown() (LEAK_021)
 *
 * <p>Тип сценария: leak; класс: thread_leak.
 * Домен памяти: threads.
 * Механизм: пул потоков создаётся на запрос и не закрывается.</p>
 *
 * <p>Ожидаемое поведение: число потоков растёт неограниченно, потоковые стеки вне кучи</p>
 * <p>Ожидаемые телеметрические признаки: G1: рост кучи; container telemetry: рост RSS/threads</p>
 *
 * <p>Авторская разметка сгенерирована tools/gen_apps.py; логика сценария задаётся исключительно составом механизмов и параметрами.</p>
 */
public final class Leak021 {
    public static void main(String[] args) {
        App.run(define());
    }

    public static AppDefinition define() {
        return AppDefinition.of("LEAK_021", "leak", "thread_leak")
                .description("Thread Leak: пул потоков на запрос без shutdown()")
                .expected("число потоков растёт неограниченно, потоковые стеки вне кучи")
                .expectedGrowthPattern("linear")
                .expectedMemoryDomain("threads")
                .expectedDetection("G1: рост кучи; container telemetry: рост RSS/threads")
                .retentionMechanism("пул потоков создаётся на запрос и не закрывается")
                .classificationRationale("рабочие потоки — GC roots, накапливаются без shutdown()")
                .leakTypes("Thread Leak")
                .combination("single:ThreadLeak")
                .param("threadsPerRequest", 4)
                .profile(GrowthProfile.constant())
                .load(20.0, 4.0)
                .seed(357L)
                .mechanism(Leaks.ThreadLeak::new)
                .build();
    }
}
