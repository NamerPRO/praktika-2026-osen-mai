package apps.benign;

import lab.appkit.App;
import lab.appkit.AppDefinition;
import lab.appkit.GrowthProfile;
import lab.appkit.mech.Benign;

/**
 * Виртуальные потоки завершаются (BENIGN_052)
 *
 * <p>Тип сценария: benign; класс: benign_stable.
 * Домен памяти: heap, threads.
 * Механизм: виртуальные потоки завершаются и не закрепляются.</p>
 *
 * <p>Ожидаемое поведение: число живых потоков ограничено</p>
 * <p>Ожидаемые телеметрические признаки: threads стабильно</p>
 *
 * <p>Авторская разметка сгенерирована tools/gen_apps.py; логика сценария задаётся исключительно составом механизмов и параметрами.</p>
 */
public final class Benign052 {
    public static void main(String[] args) {
        App.run(define());
    }

    public static AppDefinition define() {
        return AppDefinition.of("BENIGN_052", "benign", "benign_stable")
                .description("Виртуальные потоки завершаются")
                .expected("число живых потоков ограничено")
                .expectedGrowthPattern("constant")
                .expectedMemoryDomain("heap,threads")
                .expectedDetection("threads стабильно")
                .retentionMechanism("виртуальные потоки завершаются и не закрепляются")
                .classificationRationale("число живых потоков ограничено")
                .leakTypes("")
                .combination("single:VirtualThreadsFinish")
                .param("schemaKiB", 32)
                .profile(GrowthProfile.constant())
                .load(80.0, 8.0)
                .seed(1884L)
                .mechanism(Benign.VirtualThreadsFinish::new)
                .build();
    }
}
