package apps.leak;

import lab.appkit.App;
import lab.appkit.AppDefinition;
import lab.appkit.GrowthProfile;
import lab.appkit.mech.Leaks;

/**
 * Session Bloat: сессия на каждый запрос с сотнями атрибутов (LEAK_067)
 *
 * <p>Тип сценария: leak; класс: heap_retention.
 * Домен памяти: heap.
 * Механизм: сессия создаётся на каждый запрос и живёт до таймаута.</p>
 *
 * <p>Ожидаемое поведение: сессии живут до таймаута, память растёт под нагрузкой</p>
 * <p>Ожидаемые телеметрические признаки: G1: рост; G2: кандидат — HashMap сессии</p>
 *
 * <p>Авторская разметка сгенерирована tools/gen_apps.py; логика сценария задаётся исключительно составом механизмов и параметрами.</p>
 */
public final class Leak067 {
    public static void main(String[] args) {
        App.run(define());
    }

    public static AppDefinition define() {
        return AppDefinition.of("LEAK_067", "leak", "heap_retention")
                .description("Session Bloat: сессия на каждый запрос с сотнями атрибутов")
                .expected("сессии живут до таймаута, память растёт под нагрузкой")
                .expectedGrowthPattern("linear")
                .expectedMemoryDomain("heap")
                .expectedDetection("G1: рост; G2: кандидат — HashMap сессии")
                .retentionMechanism("сессия создаётся на каждый запрос и живёт до таймаута")
                .classificationRationale("накопленные атрибуты сессий исчерпывают память под нагрузкой")
                .leakTypes("Session Bloat")
                .combination("single:SessionBloat")
                .param("attrKiB", 1)
                .param("attrs", 100)
                .profile(GrowthProfile.constant())
                .load(50.0, 4.0)
                .seed(1139L)
                .mechanism(Leaks.SessionBloat::new)
                .build();
    }
}
