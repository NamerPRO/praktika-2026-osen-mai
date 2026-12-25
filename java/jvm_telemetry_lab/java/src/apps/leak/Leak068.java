package apps.leak;

import lab.appkit.App;
import lab.appkit.AppDefinition;
import lab.appkit.GrowthProfile;
import lab.appkit.mech.Leaks;

/**
 * Session Bloat с крупными сессиями (LEAK_068)
 *
 * <p>Тип сценария: leak; класс: heap_retention.
 * Домен памяти: heap.
 * Механизм: сессия создаётся на каждый запрос и живёт до таймаута.</p>
 *
 * <p>Ожидаемое поведение: быстрое накопление сессионных данных</p>
 * <p>Ожидаемые телеметрические признаки: G1: крутой рост</p>
 *
 * <p>Авторская разметка сгенерирована tools/gen_apps.py; логика сценария задаётся исключительно составом механизмов и параметрами.</p>
 */
public final class Leak068 {
    public static void main(String[] args) {
        App.run(define());
    }

    public static AppDefinition define() {
        return AppDefinition.of("LEAK_068", "leak", "heap_retention")
                .description("Session Bloat с крупными сессиями")
                .expected("быстрое накопление сессионных данных")
                .expectedGrowthPattern("linear")
                .expectedMemoryDomain("heap")
                .expectedDetection("G1: крутой рост")
                .retentionMechanism("сессия создаётся на каждый запрос и живёт до таймаута")
                .classificationRationale("накопленные атрибуты сессий исчерпывают память под нагрузкой")
                .leakTypes("Session Bloat")
                .combination("single:SessionBloat")
                .param("attrKiB", 2)
                .param("attrs", 500)
                .profile(GrowthProfile.constant())
                .load(30.0, 4.0)
                .seed(1156L)
                .mechanism(Leaks.SessionBloat::new)
                .build();
    }
}
