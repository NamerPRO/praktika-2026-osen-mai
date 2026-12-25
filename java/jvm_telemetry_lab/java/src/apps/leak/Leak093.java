package apps.leak;

import lab.appkit.App;
import lab.appkit.AppDefinition;
import lab.appkit.GrowthProfile;
import lab.appkit.mech.Leaks;

/**
 * Комбинация: ThreadLocal на пуле + неограниченный кэш (LEAK_093)
 *
 * <p>Тип сценария: leak; класс: heap_retention.
 * Домен памяти: heap.
 * Механизм: ThreadLocal не очищается на переиспользуемых потоках + HashMap-кэш без вытеснения и TTL.</p>
 *
 * <p>Ожидаемое поведение: растут два независимых показателя: контекст потоков и кэш</p>
 * <p>Ожидаемые телеметрические признаки: G1: рост; G2: несколько кандидатов с ростом</p>
 *
 * <p>Авторская разметка сгенерирована tools/gen_apps.py; логика сценария задаётся исключительно составом механизмов и параметрами.</p>
 */
public final class Leak093 {
    public static void main(String[] args) {
        App.run(define());
    }

    public static AppDefinition define() {
        return AppDefinition.of("LEAK_093", "leak", "heap_retention")
                .description("Комбинация: ThreadLocal на пуле + неограниченный кэш")
                .expected("растут два независимых показателя: контекст потоков и кэш")
                .expectedGrowthPattern("linear")
                .expectedMemoryDomain("heap")
                .expectedDetection("G1: рост; G2: несколько кандидатов с ростом")
                .retentionMechanism("ThreadLocal не очищается на переиспользуемых потоках + HashMap-кэш без вытеснения и TTL")
                .classificationRationale("контекст предыдущего запроса остаётся на потоке пула | карта растёт неограниченно и удерживает крупные значения")
                .leakTypes("ThreadLocal,DIY Cache")
                .combination("ThreadLocalReused, DiyCache")
                .param("contextKiB", 128)
                .param("keySpace", 500000)
                .param("valueKiB", 256)
                .profile(GrowthProfile.constant())
                .load(50.0, 8.0)
                .seed(1581L)
                .mechanism(Leaks.ThreadLocalReused::new)
                .mechanism(Leaks.DiyCache::new)
                .build();
    }
}
