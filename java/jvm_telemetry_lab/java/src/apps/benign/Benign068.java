package apps.benign;

import lab.appkit.App;
import lab.appkit.AppDefinition;
import lab.appkit.GrowthProfile;
import lab.appkit.mech.Benign;

/**
 * Строгое ограничение входа (BENIGN_068)
 *
 * <p>Тип сценария: benign; класс: benign_streaming.
 * Домен памяти: heap.
 * Механизм: слишком большой вход отклоняется до обработки.</p>
 *
 * <p>Ожидаемое поведение: высокая доля отказов без утечки</p>
 * <p>Ожидаемые телеметрические признаки: стабильно</p>
 *
 * <p>Авторская разметка сгенерирована tools/gen_apps.py; логика сценария задаётся исключительно составом механизмов и параметрами.</p>
 */
public final class Benign068 {
    public static void main(String[] args) {
        App.run(define());
    }

    public static AppDefinition define() {
        return AppDefinition.of("BENIGN_068", "benign", "benign_streaming")
                .description("Строгое ограничение входа")
                .expected("высокая доля отказов без утечки")
                .expectedGrowthPattern("constant")
                .expectedMemoryDomain("heap")
                .expectedDetection("стабильно")
                .retentionMechanism("слишком большой вход отклоняется до обработки")
                .classificationRationale("объём памяти ограничен валидацией")
                .leakTypes("")
                .combination("single:InputValidated")
                .param("maxInputKiB", 64)
                .profile(GrowthProfile.constant())
                .load(80.0, 4.0)
                .seed(2156L)
                .mechanism(Benign.InputValidated::new)
                .build();
    }
}
