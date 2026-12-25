package apps.leak;

import lab.appkit.App;
import lab.appkit.AppDefinition;
import lab.appkit.GrowthProfile;
import lab.appkit.mech.Leaks;

/**
 * ClassLoader Leak: новый URLClassLoader на каждую загрузку плагина (LEAK_040)
 *
 * <p>Тип сценария: leak; класс: metaspace_growth.
 * Домен памяти: metaspace.
 * Механизм: URLClassLoader не собирается, пока живы его классы/экземпляры.</p>
 *
 * <p>Ожидаемое поведение: Metaspace и число классов растут, ClassLoader не собирается</p>
 * <p>Ожидаемые телеметрические признаки: H_meta: рост Metaspace; classLoad растёт, classUnload отсутствует</p>
 *
 * <p>Авторская разметка сгенерирована tools/gen_apps.py; логика сценария задаётся исключительно составом механизмов и параметрами.</p>
 */
public final class Leak040 {
    public static void main(String[] args) {
        App.run(define());
    }

    public static AppDefinition define() {
        return AppDefinition.of("LEAK_040", "leak", "metaspace_growth")
                .description("ClassLoader Leak: новый URLClassLoader на каждую загрузку плагина")
                .expected("Metaspace и число классов растут, ClassLoader не собирается")
                .expectedGrowthPattern("linear")
                .expectedMemoryDomain("metaspace")
                .expectedDetection("H_meta: рост Metaspace; classLoad растёт, classUnload отсутствует")
                .retentionMechanism("URLClassLoader не собирается, пока живы его классы/экземпляры")
                .classificationRationale("каждая загрузка навсегда оставляет свой ClassLoader и метаданные")
                .leakTypes("ClassLoader Leak")
                .combination("single:ClassLoaderLeak")
                .param("classPayloadKiB", 8)
                .param("classesPerStep", 3)
                .profile(GrowthProfile.constant())
                .load(5.0, 2.0)
                .seed(680L)
                .mechanism(Leaks.ClassLoaderLeak::new)
                .build();
    }
}
