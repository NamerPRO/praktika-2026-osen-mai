package apps.leak;

import lab.appkit.App;
import lab.appkit.AppDefinition;
import lab.appkit.GrowthProfile;
import lab.appkit.mech.Leaks;

/**
 * Комбинация: утечка ClassLoader + утечка потоков (LEAK_096)
 *
 * <p>Тип сценария: leak; класс: metaspace_growth.
 * Домен памяти: metaspace, threads.
 * Механизм: URLClassLoader не собирается, пока живы его классы/экземпляры + пул потоков создаётся на запрос и не закрывается.</p>
 *
 * <p>Ожидаемое поведение: растут Metaspace и число потоков</p>
 * <p>Ожидаемые телеметрические признаки: H_meta + container: metaspace и threads</p>
 *
 * <p>Авторская разметка сгенерирована tools/gen_apps.py; логика сценария задаётся исключительно составом механизмов и параметрами.</p>
 */
public final class Leak096 {
    public static void main(String[] args) {
        App.run(define());
    }

    public static AppDefinition define() {
        return AppDefinition.of("LEAK_096", "leak", "metaspace_growth")
                .description("Комбинация: утечка ClassLoader + утечка потоков")
                .expected("растут Metaspace и число потоков")
                .expectedGrowthPattern("linear")
                .expectedMemoryDomain("metaspace,threads")
                .expectedDetection("H_meta + container: metaspace и threads")
                .retentionMechanism("URLClassLoader не собирается, пока живы его классы/экземпляры + пул потоков создаётся на запрос и не закрывается")
                .classificationRationale("каждая загрузка навсегда оставляет свой ClassLoader и метаданные | рабочие потоки — GC roots, накапливаются без shutdown()")
                .leakTypes("ClassLoader Leak,Thread Leak")
                .combination("ClassLoaderLeak, ThreadLeak")
                .param("classPayloadKiB", 8)
                .param("classesPerStep", 3)
                .param("threadsPerRequest", 2)
                .profile(GrowthProfile.constant())
                .load(8.0, 2.0)
                .seed(1632L)
                .mechanism(Leaks.ClassLoaderLeak::new)
                .mechanism(Leaks.ThreadLeak::new)
                .build();
    }
}
