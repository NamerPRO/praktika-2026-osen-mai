package apps.benign;

import lab.appkit.App;
import lab.appkit.AppDefinition;
import lab.appkit.GrowthProfile;
import lab.appkit.mech.Benign;

/**
 * Комбинация: ограниченные метрики + отменяемые задачи (BENIGN_081)
 *
 * <p>Тип сценария: benign; класс: benign_stable.
 * Домен памяти: heap, threads.
 * Механизм: метрики с ограниченным набором значений тегов + периодические задачи корректно отменяются.</p>
 *
 * <p>Ожидаемое поведение: кардинальность и число задач ограничены</p>
 * <p>Ожидаемые телеметрические признаки: стабильно</p>
 *
 * <p>Авторская разметка сгенерирована tools/gen_apps.py; логика сценария задаётся исключительно составом механизмов и параметрами.</p>
 */
public final class Benign081 {
    public static void main(String[] args) {
        App.run(define());
    }

    public static AppDefinition define() {
        return AppDefinition.of("BENIGN_081", "benign", "benign_stable")
                .description("Комбинация: ограниченные метрики + отменяемые задачи")
                .expected("кардинальность и число задач ограничены")
                .expectedGrowthPattern("constant")
                .expectedMemoryDomain("heap,threads")
                .expectedDetection("стабильно")
                .retentionMechanism("метрики с ограниченным набором значений тегов + периодические задачи корректно отменяются")
                .classificationRationale("кардинальность ограничена | число активных задач ограничено")
                .leakTypes("")
                .combination("MetricsBoundedTags, TimerTaskCancelled")
                .param("payloadKiB", 32)
                .profile(GrowthProfile.constant())
                .load(70.0, 4.0)
                .seed(2377L)
                .mechanism(Benign.MetricsBoundedTags::new)
                .mechanism(Benign.TimerTaskCancelled::new)
                .build();
    }
}
