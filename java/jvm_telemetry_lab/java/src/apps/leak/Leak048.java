package apps.leak;

import lab.appkit.App;
import lab.appkit.AppDefinition;
import lab.appkit.GrowthProfile;
import lab.appkit.mech.Leaks;

/**
 * Timer Retention: Timer не отменяется (LEAK_048)
 *
 * <p>Тип сценария: leak; класс: heap_retention.
 * Домен памяти: heap.
 * Механизм: Timer не отменяется и удерживает замыкание.</p>
 *
 * <p>Ожидаемое поведение: каждый Timer держит payload и поток</p>
 * <p>Ожидаемые телеметрические признаки: G1: рост; threads растёт</p>
 *
 * <p>Авторская разметка сгенерирована tools/gen_apps.py; логика сценария задаётся исключительно составом механизмов и параметрами.</p>
 */
public final class Leak048 {
    public static void main(String[] args) {
        App.run(define());
    }

    public static AppDefinition define() {
        return AppDefinition.of("LEAK_048", "leak", "heap_retention")
                .description("Timer Retention: Timer не отменяется")
                .expected("каждый Timer держит payload и поток")
                .expectedGrowthPattern("linear")
                .expectedMemoryDomain("heap")
                .expectedDetection("G1: рост; threads растёт")
                .retentionMechanism("Timer не отменяется и удерживает замыкание")
                .classificationRationale("поток Timer-а держит payload до конца процесса")
                .leakTypes("Timer / SSE Leak")
                .combination("single:TimerRetention")
                .param("payloadKiB", 64)
                .profile(GrowthProfile.constant())
                .load(40.0, 4.0)
                .seed(816L)
                .mechanism(Leaks.TimerRetention::new)
                .build();
    }
}
