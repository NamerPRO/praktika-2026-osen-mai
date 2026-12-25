package apps.leak;

import lab.appkit.App;
import lab.appkit.AppDefinition;
import lab.appkit.GrowthProfile;
import lab.appkit.mech.Leaks;

/**
 * Timer / SSE Leak с крупными emitter (LEAK_037)
 *
 * <p>Тип сценария: leak; класс: heap_retention.
 * Домен памяти: heap.
 * Механизм: задача scheduleAtFixedRate никогда не отменяется.</p>
 *
 * <p>Ожидаемое поведение: быстрый рост задолженности планировщика</p>
 * <p>Ожидаемые телеметрические признаки: G1 + container: RAM растёт вместе с heap</p>
 *
 * <p>Авторская разметка сгенерирована tools/gen_apps.py; логика сценария задаётся исключительно составом механизмов и параметрами.</p>
 */
public final class Leak037 {
    public static void main(String[] args) {
        App.run(define());
    }

    public static AppDefinition define() {
        return AppDefinition.of("LEAK_037", "leak", "heap_retention")
                .description("Timer / SSE Leak с крупными emitter")
                .expected("быстрый рост задолженности планировщика")
                .expectedGrowthPattern("linear")
                .expectedMemoryDomain("heap")
                .expectedDetection("G1 + container: RAM растёт вместе с heap")
                .retentionMechanism("задача scheduleAtFixedRate никогда не отменяется")
                .classificationRationale("зомби-задача удерживает emitter и связанные объекты")
                .leakTypes("Timer / SSE Leak")
                .combination("single:TimerSseLeak")
                .param("payloadKiB", 512)
                .param("periodMs", 500)
                .profile(GrowthProfile.constant())
                .load(50.0, 4.0)
                .seed(629L)
                .mechanism(Leaks.TimerSseLeak::new)
                .build();
    }
}
