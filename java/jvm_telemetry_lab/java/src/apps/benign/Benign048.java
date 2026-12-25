package apps.benign;

import lab.appkit.App;
import lab.appkit.AppDefinition;
import lab.appkit.GrowthProfile;
import lab.appkit.mech.Benign;

/**
 * Снятие наблюдателя с крупным состоянием (BENIGN_048)
 *
 * <p>Тип сценария: benign; класс: benign_stable.
 * Домен памяти: heap.
 * Механизм: наблюдатель подключается и снимается в том же запросе.</p>
 *
 * <p>Ожидаемое поведение: память освобождается</p>
 * <p>Ожидаемые телеметрические признаки: стабильно</p>
 *
 * <p>Авторская разметка сгенерирована tools/gen_apps.py; логика сценария задаётся исключительно составом механизмов и параметрами.</p>
 */
public final class Benign048 {
    public static void main(String[] args) {
        App.run(define());
    }

    public static AppDefinition define() {
        return AppDefinition.of("BENIGN_048", "benign", "benign_stable")
                .description("Снятие наблюдателя с крупным состоянием")
                .expected("память освобождается")
                .expectedGrowthPattern("constant")
                .expectedMemoryDomain("heap")
                .expectedDetection("стабильно")
                .retentionMechanism("наблюдатель подключается и снимается в том же запросе")
                .classificationRationale("захваченное состояние освобождается")
                .leakTypes("")
                .combination("single:ObserverListenerRemoved")
                .param("stateKiB", 64)
                .profile(GrowthProfile.constant())
                .load(50.0, 4.0)
                .seed(1816L)
                .mechanism(Benign.ObserverListenerRemoved::new)
                .build();
    }
}
