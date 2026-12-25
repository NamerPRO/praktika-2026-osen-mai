package apps.benign;

import lab.appkit.App;
import lab.appkit.AppDefinition;
import lab.appkit.GrowthProfile;
import lab.appkit.mech.Benign;

/**
 * Комбинация: виртуальные потоки + потоковый разбор (BENIGN_093)
 *
 * <p>Тип сценария: benign; класс: benign_stable.
 * Домен памяти: heap, threads.
 * Механизм: виртуальные потоки завершаются и не закрепляются + потоковая обработка по чанкам без удержания входа.</p>
 *
 * <p>Ожидаемое поведение: потоки завершаются, чанки освобождаются</p>
 * <p>Ожидаемые телеметрические признаки: стабильно</p>
 *
 * <p>Авторская разметка сгенерирована tools/gen_apps.py; логика сценария задаётся исключительно составом механизмов и параметрами.</p>
 */
public final class Benign093 {
    public static void main(String[] args) {
        App.run(define());
    }

    public static AppDefinition define() {
        return AppDefinition.of("BENIGN_093", "benign", "benign_stable")
                .description("Комбинация: виртуальные потоки + потоковый разбор")
                .expected("потоки завершаются, чанки освобождаются")
                .expectedGrowthPattern("constant")
                .expectedMemoryDomain("heap,threads")
                .expectedDetection("стабильно")
                .retentionMechanism("виртуальные потоки завершаются и не закрепляются + потоковая обработка по чанкам без удержания входа")
                .classificationRationale("число живых потоков ограничено | память пропорциональна одному чанку")
                .leakTypes("")
                .combination("VirtualThreadsFinish, StreamingParse")
                .param("schemaKiB", 48)
                .param("chunkKiB", 8)
                .param("chunks", 48)
                .profile(GrowthProfile.constant())
                .load(70.0, 8.0)
                .seed(2581L)
                .mechanism(Benign.VirtualThreadsFinish::new)
                .mechanism(Benign.StreamingParse::new)
                .build();
    }
}
