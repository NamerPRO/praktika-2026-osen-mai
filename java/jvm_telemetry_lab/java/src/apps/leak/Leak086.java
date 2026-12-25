package apps.leak;

import lab.appkit.App;
import lab.appkit.AppDefinition;
import lab.appkit.GrowthProfile;
import lab.appkit.mech.Leaks;

/**
 * Properties Growth с большим числом ключей (LEAK_086)
 *
 * <p>Тип сценария: leak; класс: unbounded_growth.
 * Домен памяти: heap.
 * Механизм: долгоживущий Properties с постоянным добавлением ключей.</p>
 *
 * <p>Ожидаемое поведение: много мелких записей</p>
 * <p>Ожидаемые телеметрические признаки: G2: рост числа записей</p>
 *
 * <p>Авторская разметка сгенерирована tools/gen_apps.py; логика сценария задаётся исключительно составом механизмов и параметрами.</p>
 */
public final class Leak086 {
    public static void main(String[] args) {
        App.run(define());
    }

    public static AppDefinition define() {
        return AppDefinition.of("LEAK_086", "leak", "unbounded_growth")
                .description("Properties Growth с большим числом ключей")
                .expected("много мелких записей")
                .expectedGrowthPattern("linear")
                .expectedMemoryDomain("heap")
                .expectedDetection("G2: рост числа записей")
                .retentionMechanism("долгоживущий Properties с постоянным добавлением ключей")
                .classificationRationale("структура растёт неограниченно")
                .leakTypes("Properties Growth")
                .combination("single:PropertiesGrowth")
                .param("perRequest", 1000)
                .param("valueChars", 128)
                .profile(GrowthProfile.constant())
                .load(40.0, 4.0)
                .seed(1462L)
                .mechanism(Leaks.PropertiesGrowth::new)
                .build();
    }
}
