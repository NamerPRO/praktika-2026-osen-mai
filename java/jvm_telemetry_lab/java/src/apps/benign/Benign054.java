package apps.benign;

import lab.appkit.App;
import lab.appkit.AppDefinition;
import lab.appkit.GrowthProfile;
import lab.appkit.mech.Benign;

/**
 * Потоковая обработка по чанкам (BENIGN_054)
 *
 * <p>Тип сценария: benign; класс: benign_streaming.
 * Домен памяти: heap.
 * Механизм: потоковая обработка по чанкам без удержания входа.</p>
 *
 * <p>Ожидаемое поведение: память пропорциональна одному чанку</p>
 * <p>Ожидаемые телеметрические признаки: G1: стабильно</p>
 *
 * <p>Авторская разметка сгенерирована tools/gen_apps.py; логика сценария задаётся исключительно составом механизмов и параметрами.</p>
 */
public final class Benign054 {
    public static void main(String[] args) {
        App.run(define());
    }

    public static AppDefinition define() {
        return AppDefinition.of("BENIGN_054", "benign", "benign_streaming")
                .description("Потоковая обработка по чанкам")
                .expected("память пропорциональна одному чанку")
                .expectedGrowthPattern("constant")
                .expectedMemoryDomain("heap")
                .expectedDetection("G1: стабильно")
                .retentionMechanism("потоковая обработка по чанкам без удержания входа")
                .classificationRationale("память пропорциональна одному чанку")
                .leakTypes("")
                .combination("single:StreamingParse")
                .param("chunkKiB", 8)
                .param("chunks", 32)
                .profile(GrowthProfile.constant())
                .load(60.0, 4.0)
                .seed(1918L)
                .mechanism(Benign.StreamingParse::new)
                .build();
    }
}
