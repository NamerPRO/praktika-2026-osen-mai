package apps.leak;

import lab.appkit.App;
import lab.appkit.AppDefinition;
import lab.appkit.GrowthProfile;
import lab.appkit.mech.Leaks;

/**
 * String Interner Growth с короткими строками (LEAK_088)
 *
 * <p>Тип сценария: leak; класс: unbounded_growth.
 * Домен памяти: heap.
 * Механизм: ручной interner строк с сильными ссылками.</p>
 *
 * <p>Ожидаемое поведение: много мелких строк</p>
 * <p>Ожидаемые телеметрические признаки: G2: String как кандидат</p>
 *
 * <p>Авторская разметка сгенерирована tools/gen_apps.py; логика сценария задаётся исключительно составом механизмов и параметрами.</p>
 */
public final class Leak088 {
    public static void main(String[] args) {
        App.run(define());
    }

    public static AppDefinition define() {
        return AppDefinition.of("LEAK_088", "leak", "unbounded_growth")
                .description("String Interner Growth с короткими строками")
                .expected("много мелких строк")
                .expectedGrowthPattern("linear")
                .expectedMemoryDomain("heap")
                .expectedDetection("G2: String как кандидат")
                .retentionMechanism("ручной interner строк с сильными ссылками")
                .classificationRationale("пул интернированных строк растёт неограниченно")
                .leakTypes("String Interner")
                .combination("single:InternerGrowth")
                .param("len", 64)
                .param("perRequest", 500)
                .profile(GrowthProfile.constant())
                .load(40.0, 4.0)
                .seed(1496L)
                .mechanism(Leaks.InternerGrowth::new)
                .build();
    }
}
