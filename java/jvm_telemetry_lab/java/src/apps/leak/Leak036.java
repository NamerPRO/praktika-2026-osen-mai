package apps.leak;

import lab.appkit.App;
import lab.appkit.AppDefinition;
import lab.appkit.GrowthProfile;
import lab.appkit.mech.Leaks;

/**
 * Timer / SSE Leak: периодические задачи не отменяются (LEAK_036)
 *
 * <p>Тип сценария: leak; класс: heap_retention.
 * Домен памяти: heap.
 * Механизм: задача scheduleAtFixedRate никогда не отменяется.</p>
 *
 * <p>Ожидаемое поведение: зомби-задачи удерживают emitter</p>
 * <p>Ожидаемые телеметрические признаки: G1: рост; G2: кандидат — emitter byte[]</p>
 *
 * <p>Авторская разметка сгенерирована tools/gen_apps.py; логика сценария задаётся исключительно составом механизмов и параметрами.</p>
 */
public final class Leak036 {
    public static void main(String[] args) {
        App.run(define());
    }

    public static AppDefinition define() {
        return AppDefinition.of("LEAK_036", "leak", "heap_retention")
                .description("Timer / SSE Leak: периодические задачи не отменяются")
                .expected("зомби-задачи удерживают emitter")
                .expectedGrowthPattern("linear")
                .expectedMemoryDomain("heap")
                .expectedDetection("G1: рост; G2: кандидат — emitter byte[]")
                .retentionMechanism("задача scheduleAtFixedRate никогда не отменяется")
                .classificationRationale("зомби-задача удерживает emitter и связанные объекты")
                .leakTypes("Timer / SSE Leak")
                .combination("single:TimerSseLeak")
                .param("payloadKiB", 128)
                .param("periodMs", 1000)
                .profile(GrowthProfile.constant())
                .load(30.0, 4.0)
                .seed(612L)
                .mechanism(Leaks.TimerSseLeak::new)
                .build();
    }
}
