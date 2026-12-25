package apps.leak;

import lab.appkit.App;
import lab.appkit.AppDefinition;
import lab.appkit.GrowthProfile;
import lab.appkit.mech.Leaks;

/**
 * Listener Chain: PropertyChangeListener не отписывается (LEAK_065)
 *
 * <p>Тип сценария: leak; класс: heap_retention.
 * Домен памяти: heap.
 * Механизм: цепочка PropertyChangeListener не отписывается.</p>
 *
 * <p>Ожидаемое поведение: цепочка слушателей держит payload</p>
 * <p>Ожидаемые телеметрические признаки: G2: кандидат — лямбда/listener</p>
 *
 * <p>Авторская разметка сгенерирована tools/gen_apps.py; логика сценария задаётся исключительно составом механизмов и параметрами.</p>
 */
public final class Leak065 {
    public static void main(String[] args) {
        App.run(define());
    }

    public static AppDefinition define() {
        return AppDefinition.of("LEAK_065", "leak", "heap_retention")
                .description("Listener Chain: PropertyChangeListener не отписывается")
                .expected("цепочка слушателей держит payload")
                .expectedGrowthPattern("linear")
                .expectedMemoryDomain("heap")
                .expectedDetection("G2: кандидат — лямбда/listener")
                .retentionMechanism("цепочка PropertyChangeListener не отписывается")
                .classificationRationale("каждый listener замыкает payload и остаётся в общем списке")
                .leakTypes("Observer Leak")
                .combination("single:ListenerChain")
                .param("payloadKiB", 256)
                .profile(GrowthProfile.constant())
                .load(50.0, 4.0)
                .seed(1105L)
                .mechanism(Leaks.ListenerChain::new)
                .build();
    }
}
