package apps.leak;

import lab.appkit.App;
import lab.appkit.AppDefinition;
import lab.appkit.GrowthProfile;
import lab.appkit.mech.Leaks;

/**
 * ThreadLocal-кэш на большом числе виртуальных потоков (LEAK_020)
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
public final class Leak020 {
    public static void main(String[] args) {
        App.run(define());
    }

    public static AppDefinition define() {
        return AppDefinition.of("LEAK_020", "non_leak_bounded", "bounded_context")
                .description("ThreadLocal-кэш на большом числе виртуальных потоков")
                .expected("временные виртуальные потоки завершаются; постоянная часть ограничена числом из start()")
                .expectedGrowthPattern("step")
                .expectedMemoryDomain("heap")
                .expectedDetection("G1: ограниченное плато")
                .retentionMechanism("ThreadLocal-кэш библиотеки на виртуальных потоках не переиспользуется")
                .classificationRationale("каждый поток создаёт заново и удерживает объект до завершения")
                .leakTypes("ThreadLocal")
                .combination("single:ThreadLocalVirtualThreads")
                .param("schemaKiB", 50)
                .param("threads", 500)
                .profile(GrowthProfile.constant())
                .load(60.0, 6.0)
                .seed(340L)
                .mechanism(Leaks.ThreadLocalVirtualThreads::new)
                .build();
    }
}
