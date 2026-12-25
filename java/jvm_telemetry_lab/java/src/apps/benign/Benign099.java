package apps.benign;

import lab.appkit.App;
import lab.appkit.AppDefinition;
import lab.appkit.GrowthProfile;
import lab.appkit.mech.Benign;

/**
 * Комбинация: изменение нагрузки + пул + клиент (BENIGN_099)
 *
 * <p>Тип сценария: benign; класс: benign_load_change.
 * Домен памяти: heap, threads.
 * Механизм: память не зависит от интенсивности запросов + один управляемый пул, корректное завершение + один переиспользуемый HttpClient.</p>
 *
 * <p>Ожидаемое поведение: память не зависит от нагрузки</p>
 * <p>Ожидаемые телеметрические признаки: G1: наклон ~0 при меняющейся нагрузке</p>
 *
 * <p>Авторская разметка сгенерирована tools/gen_apps.py; логика сценария задаётся исключительно составом механизмов и параметрами.</p>
 */
public final class Benign099 {
    public static void main(String[] args) {
        App.run(define());
    }

    public static AppDefinition define() {
        return AppDefinition.of("BENIGN_099", "benign", "benign_load_change")
                .description("Комбинация: изменение нагрузки + пул + клиент")
                .expected("память не зависит от нагрузки")
                .expectedGrowthPattern("constant")
                .expectedMemoryDomain("heap,threads")
                .expectedDetection("G1: наклон ~0 при меняющейся нагрузке")
                .retentionMechanism("память не зависит от интенсивности запросов + один управляемый пул, корректное завершение + один переиспользуемый HttpClient")
                .classificationRationale("аллокация и освобождение, память стабильна | число потоков ограничено | число потоков и селекторов стабильно")
                .leakTypes("")
                .combination("LoadChangeNoLeak, ThreadPoolNormal, ReusedHttpClient")
                .param("perRequestKiB", 32)
                .param("poolSize", 12)
                .param("taskKiB", 32)
                .profile(GrowthProfile.step(0.4, 80))
                .load(60.0, 8.0)
                .seed(2683L)
                .mechanism(Benign.LoadChangeNoLeak::new)
                .mechanism(Benign.ThreadPoolNormal::new)
                .mechanism(Benign.ReusedHttpClient::new)
                .build();
    }
}
