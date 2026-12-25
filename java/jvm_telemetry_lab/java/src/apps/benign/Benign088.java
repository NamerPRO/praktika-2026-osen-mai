package apps.benign;

import lab.appkit.App;
import lab.appkit.AppDefinition;
import lab.appkit.GrowthProfile;
import lab.appkit.mech.Benign;

/**
 * Комбинация: скользящее окно + генерация отчёта (BENIGN_088)
 *
 * <p>Тип сценария: benign; класс: benign_streaming.
 * Домен памяти: heap.
 * Механизм: скользящее окно на ArrayDeque фиксированного размера + генерация отчёта с освобождением промежуточных структур.</p>
 *
 * <p>Ожидаемое поведение: пики с освобождением</p>
 * <p>Ожидаемые телеметрические признаки: стабильно</p>
 *
 * <p>Авторская разметка сгенерирована tools/gen_apps.py; логика сценария задаётся исключительно составом механизмов и параметрами.</p>
 */
public final class Benign088 {
    public static void main(String[] args) {
        App.run(define());
    }

    public static AppDefinition define() {
        return AppDefinition.of("BENIGN_088", "benign", "benign_streaming")
                .description("Комбинация: скользящее окно + генерация отчёта")
                .expected("пики с освобождением")
                .expectedGrowthPattern("spike_release")
                .expectedMemoryDomain("heap")
                .expectedDetection("стабильно")
                .retentionMechanism("скользящее окно на ArrayDeque фиксированного размера + генерация отчёта с освобождением промежуточных структур")
                .classificationRationale("окно ограничено, старое вытесняется | память возвращается после запроса")
                .leakTypes("")
                .combination("SlidingWindowDeque, ReportGeneration")
                .param("eventKiB", 8)
                .param("maxWindow", 64)
                .param("rows", 8000)
                .profile(GrowthProfile.constant())
                .load(50.0, 4.0)
                .seed(2496L)
                .mechanism(Benign.SlidingWindowDeque::new)
                .mechanism(Benign.ReportGeneration::new)
                .build();
    }
}
