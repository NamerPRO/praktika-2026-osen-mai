package apps.leak;

import lab.appkit.App;
import lab.appkit.AppDefinition;
import lab.appkit.GrowthProfile;
import lab.appkit.mech.Leaks;

/**
 * Timer Retention с крупными payload (LEAK_049)
 *
 * <p>Тип сценария: leak; класс: heap_retention.
 * Домен памяти: heap.
 * Механизм: Timer не отменяется и удерживает замыкание.</p>
 *
 * <p>Ожидаемое поведение: быстрый рост удерживаемой памяти</p>
 * <p>Ожидаемые телеметрические признаки: G1: рост; G2: кандидат — Timer</p>
 *
 * <p>Авторская разметка сгенерирована tools/gen_apps.py; логика сценария задаётся исключительно составом механизмов и параметрами.</p>
 */
public final class Leak049 {
    public static void main(String[] args) {
        App.run(define());
    }

    public static AppDefinition define() {
        return AppDefinition.of("LEAK_049", "leak", "heap_retention")
                .description("Timer Retention с крупными payload")
                .expected("быстрый рост удерживаемой памяти")
                .expectedGrowthPattern("linear")
                .expectedMemoryDomain("heap")
                .expectedDetection("G1: рост; G2: кандидат — Timer")
                .retentionMechanism("Timer не отменяется и удерживает замыкание")
                .classificationRationale("поток Timer-а держит payload до конца процесса")
                .leakTypes("Timer / SSE Leak")
                .combination("single:TimerRetention")
                .param("payloadKiB", 256)
                .profile(GrowthProfile.constant())
                .load(30.0, 4.0)
                .seed(833L)
                .mechanism(Leaks.TimerRetention::new)
                .build();
    }
}
