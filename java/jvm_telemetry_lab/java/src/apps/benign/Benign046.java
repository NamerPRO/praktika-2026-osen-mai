package apps.benign;

import lab.appkit.App;
import lab.appkit.AppDefinition;
import lab.appkit.GrowthProfile;
import lab.appkit.mech.Benign;

/**
 * Отменяемые задачи с крупными payload (BENIGN_046)
 *
 * <p>Тип сценария: benign; класс: benign_timer.
 * Домен памяти: heap, threads.
 * Механизм: периодические задачи корректно отменяются.</p>
 *
 * <p>Ожидаемое поведение: завершённые задачи не удерживаются</p>
 * <p>Ожидаемые телеметрические признаки: стабильно</p>
 *
 * <p>Авторская разметка сгенерирована tools/gen_apps.py; логика сценария задаётся исключительно составом механизмов и параметрами.</p>
 */
public final class Benign046 {
    public static void main(String[] args) {
        App.run(define());
    }

    public static AppDefinition define() {
        return AppDefinition.of("BENIGN_046", "benign", "benign_timer")
                .description("Отменяемые задачи с крупными payload")
                .expected("завершённые задачи не удерживаются")
                .expectedGrowthPattern("constant")
                .expectedMemoryDomain("heap,threads")
                .expectedDetection("стабильно")
                .retentionMechanism("периодические задачи корректно отменяются")
                .classificationRationale("число активных задач ограничено")
                .leakTypes("")
                .combination("single:TimerTaskCancelled")
                .param("payloadKiB", 128)
                .profile(GrowthProfile.constant())
                .load(50.0, 4.0)
                .seed(1782L)
                .mechanism(Benign.TimerTaskCancelled::new)
                .build();
    }
}
