package apps.leak;

import lab.appkit.App;
import lab.appkit.AppDefinition;
import lab.appkit.GrowthProfile;
import lab.appkit.mech.Leaks;

/**
 * ClassLoader Leak с высокой скоростью загрузки (LEAK_041)
 *
 * <p>Тип сценария: leak; класс: metaspace_growth.
 * Домен памяти: metaspace.
 * Механизм: URLClassLoader не собирается, пока живы его классы/экземпляры.</p>
 *
 * <p>Ожидаемое поведение: быстрый рост Metaspace</p>
 * <p>Ожидаемые телеметрические признаки: H_meta: VALID с ростом used; домен metaspace</p>
 *
 * <p>Авторская разметка сгенерирована tools/gen_apps.py; логика сценария задаётся исключительно составом механизмов и параметрами.</p>
 */
public final class Leak041 {
    public static void main(String[] args) {
        App.run(define());
    }

    public static AppDefinition define() {
        return AppDefinition.of("LEAK_041", "leak", "metaspace_growth")
                .description("ClassLoader Leak с высокой скоростью загрузки")
                .expected("быстрый рост Metaspace")
                .expectedGrowthPattern("linear")
                .expectedMemoryDomain("metaspace")
                .expectedDetection("H_meta: VALID с ростом used; домен metaspace")
                .retentionMechanism("URLClassLoader не собирается, пока живы его классы/экземпляры")
                .classificationRationale("каждая загрузка навсегда оставляет свой ClassLoader и метаданные")
                .leakTypes("ClassLoader Leak")
                .combination("single:ClassLoaderLeak")
                .param("classPayloadKiB", 4)
                .param("classesPerStep", 10)
                .profile(GrowthProfile.constant())
                .load(4.0, 2.0)
                .seed(697L)
                .mechanism(Leaks.ClassLoaderLeak::new)
                .build();
    }
}
