package apps.leak;

import lab.appkit.App;
import lab.appkit.AppDefinition;
import lab.appkit.GrowthProfile;
import lab.appkit.mech.Leaks;

/**
 * HttpClient Leak: новый клиент на каждый запрос (LEAK_046)
 *
 * <p>Тип сценария: leak; класс: resource_leak.
 * Домен памяти: threads, native.
 * Механизм: новый HttpClient на каждый запрос.</p>
 *
 * <p>Ожидаемое поведение: растут потоки, селекторы и внекучные структуры</p>
 * <p>Ожидаемые телеметрические признаки: container telemetry: рост threads и native memory</p>
 *
 * <p>Авторская разметка сгенерирована tools/gen_apps.py; логика сценария задаётся исключительно составом механизмов и параметрами.</p>
 */
public final class Leak046 {
    public static void main(String[] args) {
        App.run(define());
    }

    public static AppDefinition define() {
        return AppDefinition.of("LEAK_046", "leak", "resource_leak")
                .description("HttpClient Leak: новый клиент на каждый запрос")
                .expected("растут потоки, селекторы и внекучные структуры")
                .expectedGrowthPattern("linear")
                .expectedMemoryDomain("threads,native")
                .expectedDetection("container telemetry: рост threads и native memory")
                .retentionMechanism("новый HttpClient на каждый запрос")
                .classificationRationale("каждый клиент поднимает пул потоков и NIO-селектор вне кучи")
                .leakTypes("HttpClient Leak")
                .combination("single:HttpClientLeak")
                .param("clientsPerRequest", 2)
                .profile(GrowthProfile.constant())
                .load(40.0, 4.0)
                .seed(782L)
                .mechanism(Leaks.HttpClientLeak::new)
                .build();
    }
}
