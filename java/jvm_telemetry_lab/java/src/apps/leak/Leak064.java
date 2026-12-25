package apps.leak;

import lab.appkit.App;
import lab.appkit.AppDefinition;
import lab.appkit.GrowthProfile;
import lab.appkit.mech.Leaks;

/**
 * Observer Leak с крупным состоянием (LEAK_064)
 *
 * <p>Тип сценария: leak; класс: heap_retention.
 * Домен памяти: heap.
 * Механизм: слушатель на долгоживущем окне захватывает состояние и не снимается.</p>
 *
 * <p>Ожидаемое поведение: быстрый рост</p>
 * <p>Ожидаемые телеметрические признаки: G1: крутой наклон</p>
 *
 * <p>Авторская разметка сгенерирована tools/gen_apps.py; логика сценария задаётся исключительно составом механизмов и параметрами.</p>
 */
public final class Leak064 {
    public static void main(String[] args) {
        App.run(define());
    }

    public static AppDefinition define() {
        return AppDefinition.of("LEAK_064", "leak", "heap_retention")
                .description("Observer Leak с крупным состоянием")
                .expected("быстрый рост")
                .expectedGrowthPattern("linear")
                .expectedMemoryDomain("heap")
                .expectedDetection("G1: крутой наклон")
                .retentionMechanism("слушатель на долгоживущем окне захватывает состояние и не снимается")
                .classificationRationale("не снятый listener удерживает захваченный объект")
                .leakTypes("Observer Leak")
                .combination("single:ObserverLeak")
                .param("stateMiB", 8)
                .profile(GrowthProfile.constant())
                .load(30.0, 4.0)
                .seed(1088L)
                .mechanism(Leaks.ObserverLeak::new)
                .build();
    }
}
