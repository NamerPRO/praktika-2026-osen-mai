package apps.leak;

import lab.appkit.App;
import lab.appkit.AppDefinition;
import lab.appkit.GrowthProfile;
import lab.appkit.mech.Leaks;

/**
 * ThreadLocal с отложенным проявлением (LEAK_018)
 *
 * <p>Тип сценария: non_leak_bounded; класс: bounded_context.
 * Домен памяти: heap.
 * Механизм: ThreadLocal не очищается на переиспользуемых потоках.</p>
 *
 * <p>Ожидаемое поведение: удержание контекста ограничено числом потоков пула — не неограниченная утечка</p>
 * <p>Ожидаемые телеметрические признаки: G1: стабильный уровень; роста с запросами нет</p>
 *
 * <p>Авторская разметка сгенерирована tools/gen_apps.py; логика сценария задаётся исключительно составом механизмов и параметрами.</p>
 */
public final class Leak018 {
    public static void main(String[] args) {
        App.run(define());
    }

    public static AppDefinition define() {
        return AppDefinition.of("LEAK_018", "non_leak_bounded", "bounded_context")
                .description("ThreadLocal с отложенным проявлением")
                .expected("удержание контекста ограничено числом потоков пула — не неограниченная утечка")
                .expectedGrowthPattern("linear")
                .expectedMemoryDomain("heap")
                .expectedDetection("G1: стабильный уровень; роста с запросами нет")
                .retentionMechanism("ThreadLocal не очищается на переиспользуемых потоках")
                .classificationRationale("контекст предыдущего запроса остаётся на потоке пула")
                .leakTypes("ThreadLocal")
                .combination("single:ThreadLocalReused")
                .param("contextKiB", 64)
                .profile(GrowthProfile.delayed(60, 1.0))
                .load(100.0, 8.0)
                .seed(306L)
                .mechanism(Leaks.ThreadLocalReused::new)
                .build();
    }
}
