package apps.benign;

import lab.appkit.App;
import lab.appkit.AppDefinition;
import lab.appkit.GrowthProfile;
import lab.appkit.mech.Benign;

/**
 * Виртуальные потоки с крупной схемой (BENIGN_053)
 *
 * <p>Тип сценария: benign; класс: benign_stable.
 * Домен памяти: heap, threads.
 * Механизм: виртуальные потоки завершаются и не закрепляются.</p>
 *
 * <p>Ожидаемое поведение: схема освобождается при завершении потока</p>
 * <p>Ожидаемые телеметрические признаки: стабильно</p>
 *
 * <p>Авторская разметка сгенерирована tools/gen_apps.py; логика сценария задаётся исключительно составом механизмов и параметрами.</p>
 */
public final class Benign053 {
    public static void main(String[] args) {
        App.run(define());
    }

    public static AppDefinition define() {
        return AppDefinition.of("BENIGN_053", "benign", "benign_stable")
                .description("Виртуальные потоки с крупной схемой")
                .expected("схема освобождается при завершении потока")
                .expectedGrowthPattern("constant")
                .expectedMemoryDomain("heap,threads")
                .expectedDetection("стабильно")
                .retentionMechanism("виртуальные потоки завершаются и не закрепляются")
                .classificationRationale("число живых потоков ограничено")
                .leakTypes("")
                .combination("single:VirtualThreadsFinish")
                .param("schemaKiB", 100)
                .profile(GrowthProfile.constant())
                .load(60.0, 8.0)
                .seed(1901L)
                .mechanism(Benign.VirtualThreadsFinish::new)
                .build();
    }
}
