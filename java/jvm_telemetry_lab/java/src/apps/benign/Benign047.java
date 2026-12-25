package apps.benign;

import lab.appkit.App;
import lab.appkit.AppDefinition;
import lab.appkit.GrowthProfile;
import lab.appkit.mech.Benign;

/**
 * Наблюдатель подключается и снимается (BENIGN_047)
 *
 * <p>Тип сценария: benign; класс: benign_stable.
 * Домен памяти: heap.
 * Механизм: наблюдатель подключается и снимается в том же запросе.</p>
 *
 * <p>Ожидаемое поведение: захваченное состояние освобождается</p>
 * <p>Ожидаемые телеметрические признаки: G2: нет роста listeners</p>
 *
 * <p>Авторская разметка сгенерирована tools/gen_apps.py; логика сценария задаётся исключительно составом механизмов и параметрами.</p>
 */
public final class Benign047 {
    public static void main(String[] args) {
        App.run(define());
    }

    public static AppDefinition define() {
        return AppDefinition.of("BENIGN_047", "benign", "benign_stable")
                .description("Наблюдатель подключается и снимается")
                .expected("захваченное состояние освобождается")
                .expectedGrowthPattern("constant")
                .expectedMemoryDomain("heap")
                .expectedDetection("G2: нет роста listeners")
                .retentionMechanism("наблюдатель подключается и снимается в том же запросе")
                .classificationRationale("захваченное состояние освобождается")
                .leakTypes("")
                .combination("single:ObserverListenerRemoved")
                .param("stateKiB", 8)
                .profile(GrowthProfile.constant())
                .load(60.0, 4.0)
                .seed(1799L)
                .mechanism(Benign.ObserverListenerRemoved::new)
                .build();
    }
}
