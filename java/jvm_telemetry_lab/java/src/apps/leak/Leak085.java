package apps.leak;

import lab.appkit.App;
import lab.appkit.AppDefinition;
import lab.appkit.GrowthProfile;
import lab.appkit.mech.Leaks;

/**
 * Properties Growth: долгоживущий Properties растёт (LEAK_085)
 *
 * <p>Тип сценария: leak; класс: unbounded_growth.
 * Домен памяти: heap.
 * Механизм: долгоживущий Properties с постоянным добавлением ключей.</p>
 *
 * <p>Ожидаемое поведение: структура растёт неограниченно</p>
 * <p>Ожидаемые телеметрические признаки: G2: кандидат — Hashtable$Node</p>
 *
 * <p>Авторская разметка сгенерирована tools/gen_apps.py; логика сценария задаётся исключительно составом механизмов и параметрами.</p>
 */
public final class Leak085 {
    public static void main(String[] args) {
        App.run(define());
    }

    public static AppDefinition define() {
        return AppDefinition.of("LEAK_085", "leak", "unbounded_growth")
                .description("Properties Growth: долгоживущий Properties растёт")
                .expected("структура растёт неограниченно")
                .expectedGrowthPattern("linear")
                .expectedMemoryDomain("heap")
                .expectedDetection("G2: кандидат — Hashtable$Node")
                .retentionMechanism("долгоживущий Properties с постоянным добавлением ключей")
                .classificationRationale("структура растёт неограниченно")
                .leakTypes("Properties Growth")
                .combination("single:PropertiesGrowth")
                .param("perRequest", 200)
                .param("valueChars", 512)
                .profile(GrowthProfile.constant())
                .load(50.0, 4.0)
                .seed(1445L)
                .mechanism(Leaks.PropertiesGrowth::new)
                .build();
    }
}
