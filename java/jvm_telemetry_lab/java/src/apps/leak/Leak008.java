package apps.leak;

import lab.appkit.App;
import lab.appkit.AppDefinition;
import lab.appkit.GrowthProfile;
import lab.appkit.mech.Leaks;

/**
 * Shutdown Hook с пачками запросов (LEAK_008)
 *
 * <p>Тип сценария: leak; класс: heap_retention.
 * Домен памяти: heap.
 * Механизм: поток shutdown-хука замыкает крупный объект и живёт вечно.</p>
 *
 * <p>Ожидаемое поведение: ступенчатый рост, синхронный пачкам нагрузки</p>
 * <p>Ожидаемые телеметрические признаки: G3: рост по классам, если включено ObjectCount</p>
 *
 * <p>Авторская разметка сгенерирована tools/gen_apps.py; логика сценария задаётся исключительно составом механизмов и параметрами.</p>
 */
public final class Leak008 {
    public static void main(String[] args) {
        App.run(define());
    }

    public static AppDefinition define() {
        return AppDefinition.of("LEAK_008", "leak", "heap_retention")
                .description("Shutdown Hook с пачками запросов")
                .expected("ступенчатый рост, синхронный пачкам нагрузки")
                .expectedGrowthPattern("step")
                .expectedMemoryDomain("heap")
                .expectedDetection("G3: рост по классам, если включено ObjectCount")
                .retentionMechanism("поток shutdown-хука замыкает крупный объект и живёт вечно")
                .classificationRationale("зарегистрированные хуки — GC root; замыкание удерживает объект навсегда")
                .leakTypes("Shutdown Hook")
                .combination("single:ShutdownHookLeak")
                .param("cacheMiB", 8)
                .profile(GrowthProfile.bursty(20, 3, 120))
                .load(50.0, 6.0)
                .seed(136L)
                .mechanism(Leaks.ShutdownHookLeak::new)
                .build();
    }
}
