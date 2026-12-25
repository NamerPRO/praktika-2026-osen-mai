package apps.leak;

import lab.appkit.App;
import lab.appkit.AppDefinition;
import lab.appkit.GrowthProfile;
import lab.appkit.mech.Leaks;

/**
 * Listener Chain с мелкими payload и высоким RPS (LEAK_066)
 *
 * <p>Тип сценария: leak; класс: heap_retention.
 * Домен памяти: heap.
 * Механизм: цепочка PropertyChangeListener не отписывается.</p>
 *
 * <p>Ожидаемое поведение: много слушателей, умеренный объём</p>
 * <p>Ожидаемые телеметрические признаки: G2: рост числа объектов-слушателей</p>
 *
 * <p>Авторская разметка сгенерирована tools/gen_apps.py; логика сценария задаётся исключительно составом механизмов и параметрами.</p>
 */
public final class Leak066 {
    public static void main(String[] args) {
        App.run(define());
    }

    public static AppDefinition define() {
        return AppDefinition.of("LEAK_066", "leak", "heap_retention")
                .description("Listener Chain с мелкими payload и высоким RPS")
                .expected("много слушателей, умеренный объём")
                .expectedGrowthPattern("linear")
                .expectedMemoryDomain("heap")
                .expectedDetection("G2: рост числа объектов-слушателей")
                .retentionMechanism("цепочка PropertyChangeListener не отписывается")
                .classificationRationale("каждый listener замыкает payload и остаётся в общем списке")
                .leakTypes("Observer Leak")
                .combination("single:ListenerChain")
                .param("payloadKiB", 64)
                .profile(GrowthProfile.constant())
                .load(80.0, 4.0)
                .seed(1122L)
                .mechanism(Leaks.ListenerChain::new)
                .build();
    }
}
