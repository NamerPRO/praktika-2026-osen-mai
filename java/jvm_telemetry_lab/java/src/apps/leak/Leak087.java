package apps.leak;

import lab.appkit.App;
import lab.appkit.AppDefinition;
import lab.appkit.GrowthProfile;
import lab.appkit.mech.Leaks;

/**
 * String Interner Growth: ручной interner с сильными ссылками (LEAK_087)
 *
 * <p>Тип сценария: leak; класс: unbounded_growth.
 * Домен памяти: heap.
 * Механизм: ручной interner строк с сильными ссылками.</p>
 *
 * <p>Ожидаемое поведение: пул строк растёт неограниченно</p>
 * <p>Ожидаемые телеметрические признаки: G2: кандидат — String</p>
 *
 * <p>Авторская разметка сгенерирована tools/gen_apps.py; логика сценария задаётся исключительно составом механизмов и параметрами.</p>
 */
public final class Leak087 {
    public static void main(String[] args) {
        App.run(define());
    }

    public static AppDefinition define() {
        return AppDefinition.of("LEAK_087", "leak", "unbounded_growth")
                .description("String Interner Growth: ручной interner с сильными ссылками")
                .expected("пул строк растёт неограниченно")
                .expectedGrowthPattern("linear")
                .expectedMemoryDomain("heap")
                .expectedDetection("G2: кандидат — String")
                .retentionMechanism("ручной interner строк с сильными ссылками")
                .classificationRationale("пул интернированных строк растёт неограниченно")
                .leakTypes("String Interner")
                .combination("single:InternerGrowth")
                .param("len", 256)
                .param("perRequest", 100)
                .profile(GrowthProfile.constant())
                .load(60.0, 4.0)
                .seed(1479L)
                .mechanism(Leaks.InternerGrowth::new)
                .build();
    }
}
