package apps.leak;

import lab.appkit.App;
import lab.appkit.AppDefinition;
import lab.appkit.GrowthProfile;
import lab.appkit.mech.Leaks;

/**
 * Observer Leak: слушатель не снимается и захватывает состояние (LEAK_063)
 *
 * <p>Тип сценария: leak; класс: heap_retention.
 * Домен памяти: heap.
 * Механизм: слушатель на долгоживущем окне захватывает состояние и не снимается.</p>
 *
 * <p>Ожидаемое поведение: каждый listener удерживает state</p>
 * <p>Ожидаемые телеметрические признаки: G1: рост; G2: кандидат — listener/Runnable</p>
 *
 * <p>Авторская разметка сгенерирована tools/gen_apps.py; логика сценария задаётся исключительно составом механизмов и параметрами.</p>
 */
public final class Leak063 {
    public static void main(String[] args) {
        App.run(define());
    }

    public static AppDefinition define() {
        return AppDefinition.of("LEAK_063", "leak", "heap_retention")
                .description("Observer Leak: слушатель не снимается и захватывает состояние")
                .expected("каждый listener удерживает state")
                .expectedGrowthPattern("linear")
                .expectedMemoryDomain("heap")
                .expectedDetection("G1: рост; G2: кандидат — listener/Runnable")
                .retentionMechanism("слушатель на долгоживущем окне захватывает состояние и не снимается")
                .classificationRationale("не снятый listener удерживает захваченный объект")
                .leakTypes("Observer Leak")
                .combination("single:ObserverLeak")
                .param("stateMiB", 4)
                .profile(GrowthProfile.constant())
                .load(40.0, 4.0)
                .seed(1071L)
                .mechanism(Leaks.ObserverLeak::new)
                .build();
    }
}
