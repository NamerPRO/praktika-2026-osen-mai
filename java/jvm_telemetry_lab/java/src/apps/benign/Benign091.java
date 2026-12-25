package apps.benign;

import lab.appkit.App;
import lab.appkit.AppDefinition;
import lab.appkit.GrowthProfile;
import lab.appkit.mech.Benign;

/**
 * Комбинация: снятие наблюдателей + отмена задач (BENIGN_091)
 *
 * <p>Тип сценария: benign; класс: benign_stable.
 * Домен памяти: heap, threads.
 * Механизм: наблюдатель подключается и снимается в том же запросе + периодические задачи корректно отменяются.</p>
 *
 * <p>Ожидаемое поведение: захваченные объекты освобождаются</p>
 * <p>Ожидаемые телеметрические признаки: стабильно</p>
 *
 * <p>Авторская разметка сгенерирована tools/gen_apps.py; логика сценария задаётся исключительно составом механизмов и параметрами.</p>
 */
public final class Benign091 {
    public static void main(String[] args) {
        App.run(define());
    }

    public static AppDefinition define() {
        return AppDefinition.of("BENIGN_091", "benign", "benign_stable")
                .description("Комбинация: снятие наблюдателей + отмена задач")
                .expected("захваченные объекты освобождаются")
                .expectedGrowthPattern("constant")
                .expectedMemoryDomain("heap,threads")
                .expectedDetection("стабильно")
                .retentionMechanism("наблюдатель подключается и снимается в том же запросе + периодические задачи корректно отменяются")
                .classificationRationale("захваченное состояние освобождается | число активных задач ограничено")
                .leakTypes("")
                .combination("ObserverListenerRemoved, TimerTaskCancelled")
                .param("stateKiB", 32)
                .param("payloadKiB", 32)
                .profile(GrowthProfile.constant())
                .load(60.0, 4.0)
                .seed(2547L)
                .mechanism(Benign.ObserverListenerRemoved::new)
                .mechanism(Benign.TimerTaskCancelled::new)
                .build();
    }
}
