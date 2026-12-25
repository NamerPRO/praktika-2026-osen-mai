package apps.leak;

import lab.appkit.App;
import lab.appkit.AppDefinition;
import lab.appkit.GrowthProfile;
import lab.appkit.mech.Leaks;

/**
 * Cache Key Problems с малым пространством ключей (LEAK_033)
 *
 * <p>Тип сценария: leak; класс: unbounded_growth.
 * Домен памяти: heap.
 * Механизм: мутирующий ключ ломает равенство, кэш наполняется дубликатами.</p>
 *
 * <p>Ожидаемое поведение: все ключи мутируют, кэш растёт без повторного использования</p>
 * <p>Ожидаемые телеметрические признаки: G2: дубликаты ключей; G1: рост</p>
 *
 * <p>Авторская разметка сгенерирована tools/gen_apps.py; логика сценария задаётся исключительно составом механизмов и параметрами.</p>
 */
public final class Leak033 {
    public static void main(String[] args) {
        App.run(define());
    }

    public static AppDefinition define() {
        return AppDefinition.of("LEAK_033", "leak", "unbounded_growth")
                .description("Cache Key Problems с малым пространством ключей")
                .expected("все ключи мутируют, кэш растёт без повторного использования")
                .expectedGrowthPattern("linear")
                .expectedMemoryDomain("heap")
                .expectedDetection("G2: дубликаты ключей; G1: рост")
                .retentionMechanism("мутирующий ключ ломает равенство, кэш наполняется дубликатами")
                .classificationRationale("нужное значение не находится, кэш бесконтрольно растёт")
                .leakTypes("Cache Key Problems")
                .combination("single:CacheKeyProblems")
                .param("bucket", 1000)
                .param("valueKiB", 64)
                .profile(GrowthProfile.constant())
                .load(80.0, 6.0)
                .seed(561L)
                .mechanism(Leaks.CacheKeyProblems::new)
                .build();
    }
}
