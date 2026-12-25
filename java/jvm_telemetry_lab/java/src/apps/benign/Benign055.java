package apps.benign;

import lab.appkit.App;
import lab.appkit.AppDefinition;
import lab.appkit.GrowthProfile;
import lab.appkit.mech.Benign;

/**
 * Потоковая обработка длинного входa (BENIGN_055)
 *
 * <p>Тип сценария: benign; класс: benign_streaming.
 * Домен памяти: heap.
 * Механизм: потоковая обработка по чанкам без удержания входа.</p>
 *
 * <p>Ожидаемое поведение: чанки обрабатываются и отбрасываются</p>
 * <p>Ожидаемые телеметрические признаки: стабильно</p>
 *
 * <p>Авторская разметка сгенерирована tools/gen_apps.py; логика сценария задаётся исключительно составом механизмов и параметрами.</p>
 */
public final class Benign055 {
    public static void main(String[] args) {
        App.run(define());
    }

    public static AppDefinition define() {
        return AppDefinition.of("BENIGN_055", "benign", "benign_streaming")
                .description("Потоковая обработка длинного входa")
                .expected("чанки обрабатываются и отбрасываются")
                .expectedGrowthPattern("constant")
                .expectedMemoryDomain("heap")
                .expectedDetection("стабильно")
                .retentionMechanism("потоковая обработка по чанкам без удержания входа")
                .classificationRationale("память пропорциональна одному чанку")
                .leakTypes("")
                .combination("single:StreamingParse")
                .param("chunkKiB", 16)
                .param("chunks", 128)
                .profile(GrowthProfile.constant())
                .load(40.0, 4.0)
                .seed(1935L)
                .mechanism(Benign.StreamingParse::new)
                .build();
    }
}
