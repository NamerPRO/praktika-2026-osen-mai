package apps.leak;

import lab.appkit.App;
import lab.appkit.AppDefinition;
import lab.appkit.GrowthProfile;
import lab.appkit.mech.Leaks;

/**
 * SoftReference Cache с крупными значениями (LEAK_072)
 *
 * <p>Тип сценария: leak; класс: pressure_dependent_retention.
 * Домен памяти: heap.
 * Механизм: SoftReference-кэш без вытеснения.</p>
 *
 * <p>Ожидаемое поведение: удержание зависит от давления heap; JVM очищает soft-ссылки под давлением</p>
 * <p>Ожидаемые телеметрические признаки: G1: рост до давления, затем возможна очистка</p>
 *
 * <p>Авторская разметка сгенерирована tools/gen_apps.py; логика сценария задаётся исключительно составом механизмов и параметрами.</p>
 */
public final class Leak072 {
    public static void main(String[] args) {
        App.run(define());
    }

    public static AppDefinition define() {
        return AppDefinition.of("LEAK_072", "leak", "pressure_dependent_retention")
                .description("SoftReference Cache с крупными значениями")
                .expected("удержание зависит от давления heap; JVM очищает soft-ссылки под давлением")
                .expectedGrowthPattern("linear")
                .expectedMemoryDomain("heap")
                .expectedDetection("G1: рост до давления, затем возможна очистка")
                .retentionMechanism("SoftReference-кэш без вытеснения")
                .classificationRationale("записи освобождаются только под давлением, структура растёт")
                .leakTypes("SoftReference Cache")
                .combination("single:SoftRefCacheAbuse")
                .param("valueKiB", 1024)
                .profile(GrowthProfile.constant())
                .load(30.0, 4.0)
                .seed(1224L)
                .mechanism(Leaks.SoftRefCacheAbuse::new)
                .build();
    }
}
