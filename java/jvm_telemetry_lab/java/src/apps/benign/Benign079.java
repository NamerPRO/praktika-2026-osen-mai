package apps.benign;

import lab.appkit.App;
import lab.appkit.AppDefinition;
import lab.appkit.GrowthProfile;
import lab.appkit.mech.Benign;

/**
 * Комбинация: потоковый разбор + скользящее окно (BENIGN_079)
 *
 * <p>Тип сценария: benign; класс: benign_streaming.
 * Домен памяти: heap.
 * Механизм: потоковая обработка по чанкам без удержания входа + скользящее окно на ArrayDeque фиксированного размера.</p>
 *
 * <p>Ожидаемое поведение: ограниченные буферы и окно</p>
 * <p>Ожидаемые телеметрические признаки: стабильно</p>
 *
 * <p>Авторская разметка сгенерирована tools/gen_apps.py; логика сценария задаётся исключительно составом механизмов и параметрами.</p>
 */
public final class Benign079 {
    public static void main(String[] args) {
        App.run(define());
    }

    public static AppDefinition define() {
        return AppDefinition.of("BENIGN_079", "benign", "benign_streaming")
                .description("Комбинация: потоковый разбор + скользящее окно")
                .expected("ограниченные буферы и окно")
                .expectedGrowthPattern("fill_then_flat")
                .expectedMemoryDomain("heap")
                .expectedDetection("стабильно")
                .retentionMechanism("потоковая обработка по чанкам без удержания входа + скользящее окно на ArrayDeque фиксированного размера")
                .classificationRationale("память пропорциональна одному чанку | окно ограничено, старое вытесняется")
                .leakTypes("")
                .combination("StreamingParse, SlidingWindowDeque")
                .param("chunkKiB", 8)
                .param("chunks", 64)
                .param("eventKiB", 4)
                .param("maxWindow", 128)
                .profile(GrowthProfile.constant())
                .load(60.0, 4.0)
                .seed(2343L)
                .mechanism(Benign.StreamingParse::new)
                .mechanism(Benign.SlidingWindowDeque::new)
                .build();
    }
}
