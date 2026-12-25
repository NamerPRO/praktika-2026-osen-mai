package apps.metaspace;

import lab.appkit.App;
import lab.appkit.AppDefinition;
import lab.appkit.GrowthProfile;

/**
 * MS_LEAK_01: ClassLoader Leak — новые дочерние ClassLoader удерживаются
 * навсегда, Metaspace растёт линейно (~10 классов/с).
 */
public final class MetaLeak01 {
    public static void main(String[] args) {
        App.run(define());
    }

    public static AppDefinition define() {
        return AppDefinition.of("MS_LEAK_01", "leak", "metaspace_growth")
                .description("ClassLoader Leak: retained plugin ClassLoaders, steady 10 classes/s")
                .expected("Metaspace grows linearly to about 45-55 MiB; heap stays flat; loaded classes grow without unloading")
                .expectedGrowthPattern("linear")
                .expectedMemoryDomain("metaspace")
                .expectedDetection("H_meta / M1-M4: Metaspace and loadedClassCount grow; classUnload does not compensate")
                .retentionMechanism("each second 10 fresh child ClassLoaders define a template class and stay reachable forever")
                .classificationRationale("class metadata is reachable through retained ClassLoader/Class references and cannot be unloaded")
                .leakTypes("ClassLoader Leak")
                .combination("single:ClassLoaderLeak")
                .param("classesPerSec", 10)
                .param("delaySec", 0)
                .param("maxClasses", 60000)
                .param("churnKiB", 24)
                .profile(GrowthProfile.constant())
                .load(25.0, 4.0)
                .seed(7101L)
                .mechanism(MetaLeakMech.ClassLoaderLeak::new)
                .build();
    }
}
