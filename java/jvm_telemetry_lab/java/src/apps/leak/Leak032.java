package apps.leak;

import lab.appkit.App;
import lab.appkit.AppDefinition;
import lab.appkit.GrowthProfile;
import lab.appkit.mech.Leaks;

/**
 * Cache Key Problems: мутирующий ключ ломает равенство (LEAK_032)
 *
 * <p>Тип сценария: leak; класс: unbounded_growth.
 * Домен памяти: heap.
 * Механизм: мутирующий ключ ломает равенство, кэш наполняется дубликатами.</p>
 *
 * <p>Ожидаемое поведение: кэш наполняется дубликатами, нужное значение не находится</p>
 * <p>Ожидаемые телеметрические признаки: G2: рост числа объектов-ключей без роста попаданий</p>
 *
 * <p>Авторская разметка сгенерирована tools/gen_apps.py; логика сценария задаётся исключительно составом механизмов и параметрами.</p>
 */
public final class Leak032 {
    public static void main(String[] args) {
        App.run(define());
    }

    public static AppDefinition define() {
        return AppDefinition.of("LEAK_032", "leak", "unbounded_growth")
                .description("Cache Key Problems: мутирующий ключ ломает равенство")
                .expected("кэш наполняется дубликатами, нужное значение не находится")
                .expectedGrowthPattern("linear")
                .expectedMemoryDomain("heap")
                .expectedDetection("G2: рост числа объектов-ключей без роста попаданий")
                .retentionMechanism("мутирующий ключ ломает равенство, кэш наполняется дубликатами")
                .classificationRationale("нужное значение не находится, кэш бесконтрольно растёт")
                .leakTypes("Cache Key Problems")
                .combination("single:CacheKeyProblems")
                .param("bucket", 10000)
                .param("valueKiB", 256)
                .profile(GrowthProfile.constant())
                .load(50.0, 6.0)
                .seed(544L)
                .mechanism(Leaks.CacheKeyProblems::new)
                .build();
    }
}
