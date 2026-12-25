package apps.benign;

import lab.appkit.App;
import lab.appkit.AppDefinition;
import lab.appkit.GrowthProfile;
import lab.appkit.mech.Benign;

/**
 * Комбинация: окно дедупликации + отменяемые задачи (BENIGN_089)
 *
 * <p>Тип сценария: benign; класс: benign_bounded_cache.
 * Домен памяти: heap, threads.
 * Механизм: окно дедупликации ограничено по времени + периодические задачи корректно отменяются.</p>
 *
 * <p>Ожидаемое поведение: ограничено по времени и числу задач</p>
 * <p>Ожидаемые телеметрические признаки: стабильно</p>
 *
 * <p>Авторская разметка сгенерирована tools/gen_apps.py; логика сценария задаётся исключительно составом механизмов и параметрами.</p>
 */
public final class Benign089 {
    public static void main(String[] args) {
        App.run(define());
    }

    public static AppDefinition define() {
        return AppDefinition.of("BENIGN_089", "benign", "benign_bounded_cache")
                .description("Комбинация: окно дедупликации + отменяемые задачи")
                .expected("ограничено по времени и числу задач")
                .expectedGrowthPattern("constant")
                .expectedMemoryDomain("heap,threads")
                .expectedDetection("стабильно")
                .retentionMechanism("окно дедупликации ограничено по времени + периодические задачи корректно отменяются")
                .classificationRationale("ключи истекают и удаляются | число активных задач ограничено")
                .leakTypes("")
                .combination("IdempotencyCacheTtl, TimerTaskCancelled")
                .param("ttlSec", 20)
                .param("payloadKiB", 16)
                .profile(GrowthProfile.constant())
                .load(70.0, 4.0)
                .seed(2513L)
                .mechanism(Benign.IdempotencyCacheTtl::new)
                .mechanism(Benign.TimerTaskCancelled::new)
                .build();
    }
}
