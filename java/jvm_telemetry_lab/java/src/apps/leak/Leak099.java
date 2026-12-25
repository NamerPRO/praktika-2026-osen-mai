package apps.leak;

import lab.appkit.App;
import lab.appkit.AppDefinition;
import lab.appkit.GrowthProfile;
import lab.appkit.mech.Leaks;

/**
 * Комбинация: несколько независимо растущих структур (LEAK_099)
 *
 * <p>Тип сценария: leak; класс: unbounded_growth.
 * Домен памяти: heap.
 * Механизм: статическая коллекция с постоянным ростом + ByteArrayOutputStream только дописывается + долгоживущий Properties с постоянным добавлением ключей.</p>
 *
 * <p>Ожидаемое поведение: три структуры растут параллельно</p>
 * <p>Ожидаемые телеметрические признаки: G2: несколько кандидатов с ростом</p>
 *
 * <p>Авторская разметка сгенерирована tools/gen_apps.py; логика сценария задаётся исключительно составом механизмов и параметрами.</p>
 */
public final class Leak099 {
    public static void main(String[] args) {
        App.run(define());
    }

    public static AppDefinition define() {
        return AppDefinition.of("LEAK_099", "leak", "unbounded_growth")
                .description("Комбинация: несколько независимо растущих структур")
                .expected("три структуры растут параллельно")
                .expectedGrowthPattern("linear")
                .expectedMemoryDomain("heap")
                .expectedDetection("G2: несколько кандидатов с ростом")
                .retentionMechanism("статическая коллекция с постоянным ростом + ByteArrayOutputStream только дописывается + долгоживущий Properties с постоянным добавлением ключей")
                .classificationRationale("структура не имеет предела роста | буфер потока растёт без reset() | структура растёт неограниченно")
                .leakTypes("Static Collection,Stream Growth,Properties Growth")
                .combination("StaticCollectionGrowth, ByteArrayOutputStreamGrowth, PropertiesGrowth")
                .param("bytes", 4096)
                .param("perRequest", 16)
                .param("chunkKiB", 16)
                .param("perRequest", 100)
                .param("valueChars", 256)
                .profile(GrowthProfile.constant())
                .load(50.0, 4.0)
                .seed(1683L)
                .mechanism(Leaks.StaticCollectionGrowth::new)
                .mechanism(Leaks.ByteArrayOutputStreamGrowth::new)
                .mechanism(Leaks.PropertiesGrowth::new)
                .build();
    }
}
