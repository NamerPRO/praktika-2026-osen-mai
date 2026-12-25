package apps.leak;

import lab.appkit.App;
import lab.appkit.AppDefinition;
import lab.appkit.GrowthProfile;
import lab.appkit.mech.Leaks;

/**
 * Shutdown Hook: каждый запрос регистрирует хук, замыкающий кэш (LEAK_007)
 *
 * <p>Тип сценария: leak; класс: heap_retention.
 * Домен памяти: heap.
 * Механизм: поток shutdown-хука замыкает крупный объект и живёт вечно.</p>
 *
 * <p>Ожидаемое поведение: число хуков растёт; память не освобождается ни одним GC</p>
 * <p>Ожидаемые телеметрические признаки: G1: необратимый рост; лейбл retention via GC root</p>
 *
 * <p>Авторская разметка сгенерирована tools/gen_apps.py; логика сценария задаётся исключительно составом механизмов и параметрами.</p>
 */
public final class Leak007 {
    public static void main(String[] args) {
        App.run(define());
    }

    public static AppDefinition define() {
        return AppDefinition.of("LEAK_007", "leak", "heap_retention")
                .description("Shutdown Hook: каждый запрос регистрирует хук, замыкающий кэш")
                .expected("число хуков растёт; память не освобождается ни одним GC")
                .expectedGrowthPattern("linear")
                .expectedMemoryDomain("heap")
                .expectedDetection("G1: необратимый рост; лейбл retention via GC root")
                .retentionMechanism("поток shutdown-хука замыкает крупный объект и живёт вечно")
                .classificationRationale("зарегистрированные хуки — GC root; замыкание удерживает объект навсегда")
                .leakTypes("Shutdown Hook")
                .combination("single:ShutdownHookLeak")
                .param("cacheMiB", 24)
                .profile(GrowthProfile.constant())
                .load(25.0, 4.0)
                .seed(119L)
                .mechanism(Leaks.ShutdownHookLeak::new)
                .build();
    }
}
