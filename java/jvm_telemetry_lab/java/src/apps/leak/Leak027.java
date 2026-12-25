package apps.leak;

import lab.appkit.App;
import lab.appkit.AppDefinition;
import lab.appkit.GrowthProfile;
import lab.appkit.mech.Leaks;

/**
 * Thread Starvation: долгие синхронные операции исчерпывают пул (LEAK_027)
 *
 * <p>Тип сценария: resource_exhaustion; класс: resource_exhaustion.
 * Домен памяти: threads.
 * Механизм: долгие синхронные операции исчерпывают пул.</p>
 *
 * <p>Ожидаемое поведение: растёт глубина очереди, память стабильна</p>
 * <p>Ожидаемые телеметрические признаки: resource_exhaustion; ожидаемый суточный вердикт — не leak</p>
 *
 * <p>Авторская разметка сгенерирована tools/gen_apps.py; логика сценария задаётся исключительно составом механизмов и параметрами.</p>
 */
public final class Leak027 {
    public static void main(String[] args) {
        App.run(define());
    }

    public static AppDefinition define() {
        return AppDefinition.of("LEAK_027", "resource_exhaustion", "resource_exhaustion")
                .description("Thread Starvation: долгие синхронные операции исчерпывают пул")
                .expected("растёт глубина очереди, память стабильна")
                .expectedGrowthPattern("constant")
                .expectedMemoryDomain("threads")
                .expectedDetection("resource_exhaustion; ожидаемый суточный вердикт — не leak")
                .retentionMechanism("долгие синхронные операции исчерпывают пул")
                .classificationRationale("не утечка памяти, а истощение ограниченного ресурса — потоков")
                .leakTypes("Thread Starvation")
                .combination("single:ThreadStarvation")
                .param("longOps", 4)
                .param("slowMs", 3000)
                .profile(GrowthProfile.constant())
                .load(40.0, 8.0)
                .seed(459L)
                .mechanism(Leaks.ThreadStarvation::new)
                .build();
    }
}
