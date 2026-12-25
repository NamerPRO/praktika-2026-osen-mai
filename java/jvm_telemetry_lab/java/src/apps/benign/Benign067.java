package apps.benign;

import lab.appkit.App;
import lab.appkit.AppDefinition;
import lab.appkit.GrowthProfile;
import lab.appkit.mech.Benign;

/**
 * Валидация размера входа (BENIGN_067)
 *
 * <p>Тип сценария: benign; класс: benign_streaming.
 * Домен памяти: heap.
 * Механизм: слишком большой вход отклоняется до обработки.</p>
 *
 * <p>Ожидаемое поведение: большие входы отклоняются</p>
 * <p>Ожидаемые телеметрические признаки: стабильно</p>
 *
 * <p>Авторская разметка сгенерирована tools/gen_apps.py; логика сценария задаётся исключительно составом механизмов и параметрами.</p>
 */
public final class Benign067 {
    public static void main(String[] args) {
        App.run(define());
    }

    public static AppDefinition define() {
        return AppDefinition.of("BENIGN_067", "benign", "benign_streaming")
                .description("Валидация размера входа")
                .expected("большие входы отклоняются")
                .expectedGrowthPattern("constant")
                .expectedMemoryDomain("heap")
                .expectedDetection("стабильно")
                .retentionMechanism("слишком большой вход отклоняется до обработки")
                .classificationRationale("объём памяти ограничен валидацией")
                .leakTypes("")
                .combination("single:InputValidated")
                .param("maxInputKiB", 256)
                .profile(GrowthProfile.constant())
                .load(60.0, 4.0)
                .seed(2139L)
                .mechanism(Benign.InputValidated::new)
                .build();
    }
}
