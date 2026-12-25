package apps.leak;

import lab.appkit.App;
import lab.appkit.AppDefinition;
import lab.appkit.GrowthProfile;
import lab.appkit.mech.Leaks;

/**
 * Thread Pool Self-Submit: подзадачи в тот же пул (LEAK_028)
 *
 * <p>Тип сценария: resource_exhaustion; класс: resource_exhaustion.
 * Домен памяти: threads.
 * Механизм: подзадачи отправляются в тот же пул.</p>
 *
 * <p>Ожидаемое поведение: задачи зависают в очереди, объекты удерживаются</p>
 * <p>Ожидаемые телеметрические признаки: resource_exhaustion с удержанием задач</p>
 *
 * <p>Авторская разметка сгенерирована tools/gen_apps.py; логика сценария задаётся исключительно составом механизмов и параметрами.</p>
 */
public final class Leak028 {
    public static void main(String[] args) {
        App.run(define());
    }

    public static AppDefinition define() {
        return AppDefinition.of("LEAK_028", "resource_exhaustion", "resource_exhaustion")
                .description("Thread Pool Self-Submit: подзадачи в тот же пул")
                .expected("задачи зависают в очереди, объекты удерживаются")
                .expectedGrowthPattern("constant")
                .expectedMemoryDomain("threads")
                .expectedDetection("resource_exhaustion с удержанием задач")
                .retentionMechanism("подзадачи отправляются в тот же пул")
                .classificationRationale("свободных потоков нет — очередь не обрабатывается")
                .leakTypes("Thread Pool Self-Submit")
                .combination("single:ThreadPoolSelfSubmit")
                .param("poolSize", 3)
                .param("subtasks", 2)
                .profile(GrowthProfile.constant())
                .load(30.0, 4.0)
                .seed(476L)
                .mechanism(Leaks.ThreadPoolSelfSubmit::new)
                .build();
    }
}
