package apps.benign;

import lab.appkit.App;
import lab.appkit.AppDefinition;
import lab.appkit.GrowthProfile;
import lab.appkit.mech.Benign;

/**
 * Периодические задачи корректно отменяются (BENIGN_045)
 *
 * <p>Тип сценария: benign; класс: benign_timer.
 * Домен памяти: heap, threads.
 * Механизм: периодические задачи корректно отменяются.</p>
 *
 * <p>Ожидаемое поведение: число активных задач ограничено</p>
 * <p>Ожидаемые телеметрические признаки: threads и heap стабильны</p>
 *
 * <p>Авторская разметка сгенерирована tools/gen_apps.py; логика сценария задаётся исключительно составом механизмов и параметрами.</p>
 */
public final class Benign045 {
    public static void main(String[] args) {
        App.run(define());
    }

    public static AppDefinition define() {
        return AppDefinition.of("BENIGN_045", "benign", "benign_timer")
                .description("Периодические задачи корректно отменяются")
                .expected("число активных задач ограничено")
                .expectedGrowthPattern("constant")
                .expectedMemoryDomain("heap,threads")
                .expectedDetection("threads и heap стабильны")
                .retentionMechanism("периодические задачи корректно отменяются")
                .classificationRationale("число активных задач ограничено")
                .leakTypes("")
                .combination("single:TimerTaskCancelled")
                .param("payloadKiB", 16)
                .profile(GrowthProfile.constant())
                .load(60.0, 4.0)
                .seed(1765L)
                .mechanism(Benign.TimerTaskCancelled::new)
                .build();
    }
}
