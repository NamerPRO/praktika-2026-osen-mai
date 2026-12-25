package apps.leak;

import lab.appkit.App;
import lab.appkit.AppDefinition;
import lab.appkit.GrowthProfile;
import lab.appkit.mech.Leaks;

/**
 * ThreadLocal-кэш на виртуальных потоках: схема создаётся заново (LEAK_019)
 *
 * <p>Тип сценария: non_leak_bounded; класс: bounded_context.
 * Домен памяти: heap.
 * Механизм: ThreadLocal-кэш библиотеки на виртуальных потоках не переиспользуется.</p>
 *
 * <p>Ожидаемое поведение: временные виртуальные потоки завершаются; постоянная часть ограничена числом из start()</p>
 * <p>Ожидаемые телеметрические признаки: G1: ограниченное плато</p>
 *
 * <p>Авторская разметка сгенерирована tools/gen_apps.py; логика сценария задаётся исключительно составом механизмов и параметрами.</p>
 */
public final class Leak019 {
    public static void main(String[] args) {
        App.run(define());
    }

    public static AppDefinition define() {
        return AppDefinition.of("LEAK_019", "non_leak_bounded", "bounded_context")
                .description("ThreadLocal-кэш на виртуальных потоках: схема создаётся заново")
                .expected("временные виртуальные потоки завершаются; постоянная часть ограничена числом из start()")
                .expectedGrowthPattern("step")
                .expectedMemoryDomain("heap")
                .expectedDetection("G1: ограниченное плато")
                .retentionMechanism("ThreadLocal-кэш библиотеки на виртуальных потоках не переиспользуется")
                .classificationRationale("каждый поток создаёт заново и удерживает объект до завершения")
                .leakTypes("ThreadLocal")
                .combination("single:ThreadLocalVirtualThreads")
                .param("schemaKiB", 100)
                .param("threads", 200)
                .profile(GrowthProfile.constant())
                .load(40.0, 4.0)
                .seed(323L)
                .mechanism(Leaks.ThreadLocalVirtualThreads::new)
                .build();
    }
}
