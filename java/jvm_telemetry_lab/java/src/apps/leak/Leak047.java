package apps.leak;

import lab.appkit.App;
import lab.appkit.AppDefinition;
import lab.appkit.GrowthProfile;
import lab.appkit.mech.Leaks;

/**
 * HttpClient Leak с несколькими клиентами на запрос (LEAK_047)
 *
 * <p>Тип сценария: leak; класс: resource_leak.
 * Домен памяти: threads, native.
 * Механизм: новый HttpClient на каждый запрос.</p>
 *
 * <p>Ожидаемое поведение: быстрый рост числа потоков вне кучи</p>
 * <p>Ожидаемые телеметрические признаки: G1: слабый рост, container: сильный рост RSS</p>
 *
 * <p>Авторская разметка сгенерирована tools/gen_apps.py; логика сценария задаётся исключительно составом механизмов и параметрами.</p>
 */
public final class Leak047 {
    public static void main(String[] args) {
        App.run(define());
    }

    public static AppDefinition define() {
        return AppDefinition.of("LEAK_047", "leak", "resource_leak")
                .description("HttpClient Leak с несколькими клиентами на запрос")
                .expected("быстрый рост числа потоков вне кучи")
                .expectedGrowthPattern("linear")
                .expectedMemoryDomain("threads,native")
                .expectedDetection("G1: слабый рост, container: сильный рост RSS")
                .retentionMechanism("новый HttpClient на каждый запрос")
                .classificationRationale("каждый клиент поднимает пул потоков и NIO-селектор вне кучи")
                .leakTypes("HttpClient Leak")
                .combination("single:HttpClientLeak")
                .param("clientsPerRequest", 4)
                .profile(GrowthProfile.constant())
                .load(30.0, 4.0)
                .seed(799L)
                .mechanism(Leaks.HttpClientLeak::new)
                .build();
    }
}
