package apps.benign;

import lab.appkit.App;
import lab.appkit.AppDefinition;
import lab.appkit.GrowthProfile;
import lab.appkit.mech.Benign;

/**
 * Комбинация: завершающиеся виртуальные потоки + обычный пул (BENIGN_083)
 *
 * <p>Тип сценария: benign; класс: benign_stable.
 * Домен памяти: heap, threads.
 * Механизм: виртуальные потоки завершаются и не закрепляются + один управляемый пул, корректное завершение.</p>
 *
 * <p>Ожидаемое поведение: потоки ограничены</p>
 * <p>Ожидаемые телеметрические признаки: threads стабильно</p>
 *
 * <p>Авторская разметка сгенерирована tools/gen_apps.py; логика сценария задаётся исключительно составом механизмов и параметрами.</p>
 */
public final class Benign083 {
    public static void main(String[] args) {
        App.run(define());
    }

    public static AppDefinition define() {
        return AppDefinition.of("BENIGN_083", "benign", "benign_stable")
                .description("Комбинация: завершающиеся виртуальные потоки + обычный пул")
                .expected("потоки ограничены")
                .expectedGrowthPattern("constant")
                .expectedMemoryDomain("heap,threads")
                .expectedDetection("threads стабильно")
                .retentionMechanism("виртуальные потоки завершаются и не закрепляются + один управляемый пул, корректное завершение")
                .classificationRationale("число живых потоков ограничено | число потоков ограничено")
                .leakTypes("")
                .combination("VirtualThreadsFinish, ThreadPoolNormal")
                .param("schemaKiB", 64)
                .param("poolSize", 8)
                .param("taskKiB", 16)
                .profile(GrowthProfile.constant())
                .load(70.0, 8.0)
                .seed(2411L)
                .mechanism(Benign.VirtualThreadsFinish::new)
                .mechanism(Benign.ThreadPoolNormal::new)
                .build();
    }
}
